"""Offline tests for the one-share paper order. Nothing reaches a Gateway."""

from datetime import datetime, timezone
from types import SimpleNamespace as NS

import pytest

import paper_order
from check_connection import AccountCheckError
from paper_order import OrderBlocked, read_events, run, target_session

PAPER = "DU0000001"
NOW = datetime(2026, 12, 27, 15, tzinfo=timezone.utc)  # Sunday
REF = "TEST-2026-12-28-SPY-BUY"


class FakeIB:
    def __init__(self, accounts=(PAPER,), status="PreSubmitted", message="", crash=False):
        self.accounts, self.status, self.message = list(accounts), status, message
        self.crash = crash
        self.connected = False
        self.placed, self.open_orders, self.fills = [], [], []

    def connect(self, *args, **kwargs):
        self.connected = True

    def disconnect(self):
        pass

    def managedAccounts(self):
        return self.accounts

    def qualifyContracts(self, contract):
        return [contract]

    def reqAllOpenOrders(self):
        return self.open_orders

    def reqExecutions(self):
        return self.fills

    def sleep(self, seconds):
        pass

    def placeOrder(self, contract, order):
        self.placed.append((contract, order))
        if self.crash:
            raise ConnectionError("lost")
        status = NS(status=self.status, permId=7)
        return NS(order=order, orderStatus=status, log=[NS(message=self.message)])


@pytest.fixture
def files(monkeypatch, tmp_path):
    monkeypatch.setenv("IB_HOST", "127.0.0.1")
    monkeypatch.setenv("IB_PORT", "4002")
    monkeypatch.setenv("IB_ACCOUNT", PAPER)
    monkeypatch.delenv("TRADING_DISABLED", raising=False)
    return {"path": tmp_path / "orders.jsonl", "kill_path": tmp_path / "KILL"}


def events(files):
    return [event["event"] for event in read_events(files["path"])]


def test_preview_sends_and_logs_nothing(files):
    ib = FakeIB()
    assert run(ib, "preview", NOW, **files) == 0
    assert ib.placed == [] and events(files) == []


def test_submit_sends_exactly_one_share_and_matches_the_log(files):
    ib = FakeIB()
    assert run(ib, "submit", NOW, **files) == 0
    [(contract, order)] = ib.placed
    assert (contract.symbol, contract.currency) == ("SPY", "USD")
    assert (order.action, order.totalQuantity, order.orderType) == ("BUY", 1, "MKT")
    assert (order.tif, order.account, order.orderRef) == ("OPG", PAPER, REF)
    assert events(files) == ["submitting", "submitted"]
    assert {event["order_ref"] for event in read_events(files["path"])} == {REF}


@pytest.mark.parametrize("accounts", [[], ["U0000001"], [PAPER, "U0000001"]])
def test_failed_account_check_prevents_the_order(files, accounts):
    ib = FakeIB(accounts)
    with pytest.raises(AccountCheckError):
        run(ib, "submit", NOW, **files)
    assert ib.placed == [] and events(files) == []


def test_non_paper_config_prevents_connection(files, monkeypatch):
    monkeypatch.setenv("IB_ACCOUNT", "U0000001")
    ib = FakeIB()
    with pytest.raises(AccountCheckError):
        run(ib, "submit", NOW, **files)
    assert not ib.connected and ib.placed == []


@pytest.mark.parametrize("switch", ["file", "environment"])
def test_kill_switch_prevents_connection(files, monkeypatch, switch):
    if switch == "file":
        files["kill_path"].touch()
    else:
        monkeypatch.setenv("TRADING_DISABLED", "1")
    ib = FakeIB()
    with pytest.raises(OrderBlocked):
        run(ib, "submit", NOW, **files)
    assert not ib.connected and ib.placed == []


def test_second_submit_is_blocked_by_the_log(files):
    run(FakeIB(), "submit", NOW, **files)
    second = FakeIB()
    with pytest.raises(OrderBlocked):
        run(second, "submit", NOW, **files)
    assert second.placed == []


@pytest.mark.parametrize("where", ["open_orders", "fills"])
def test_order_known_only_to_the_broker_blocks_submission(files, where):
    ib = FakeIB()
    ib.open_orders = [NS(order=NS(orderRef=REF), orderStatus=NS(status="Submitted"))]
    ib.fills = [NS(execution=NS(orderRef=REF))]
    setattr(ib, "fills" if where == "open_orders" else "open_orders", [])
    with pytest.raises(OrderBlocked):
        run(ib, "submit", NOW, **files)
    assert ib.placed == []


def test_crash_while_submitting_blocks_a_retry(files):
    with pytest.raises(ConnectionError):
        run(FakeIB(crash=True), "submit", NOW, **files)
    assert events(files) == ["submitting"]
    with pytest.raises(OrderBlocked):
        run(FakeIB(), "submit", NOW, **files)


def test_rejection_is_logged_without_the_account_and_can_be_retried(files):
    rejected = FakeIB(status="Inactive", message=f"Rejected for {PAPER}")
    assert run(rejected, "submit", NOW, **files) == 1
    assert read_events(files["path"])[-1]["reason"] == "Rejected for DU***"
    assert PAPER not in files["path"].read_text(encoding="utf-8")
    assert run(FakeIB(), "submit", NOW, **files) == 0


def test_unclear_result_is_not_success_and_blocks_a_retry(files):
    assert run(FakeIB(status="PendingSubmit"), "submit", NOW, **files) == 1
    assert events(files)[-1] == "unknown"
    with pytest.raises(OrderBlocked):
        run(FakeIB(), "submit", NOW, **files)


def test_status_logs_a_fill_once(files):
    run(FakeIB(), "submit", NOW, **files)
    ib = FakeIB()
    ib.fills = [NS(execution=NS(orderRef=REF, shares=1, price=730.5, time=NOW))]
    run(ib, "status", NOW, **files)
    run(ib, "status", NOW, **files)
    assert events(files) == ["submitting", "submitted", "filled"]
    assert ib.placed == []


@pytest.mark.parametrize(
    ("day", "hour", "expected"),
    [(24, 20, "2026-12-28"), (25, 15, "2026-12-28"), (28, 13, "2026-12-28"), (28, 22, "2026-12-29")],
    ids=["after-early-close", "holiday", "before-open", "after-close"],
)
def test_target_is_the_next_open(day, hour, expected):
    assert target_session(datetime(2026, 12, day, hour, tzinfo=timezone.utc)) == expected


@pytest.mark.parametrize(("hour", "minute"), [(14, 20), (15, 0)], ids=["near-open", "open"])
def test_no_order_near_or_during_the_session(hour, minute):
    with pytest.raises(OrderBlocked):
        target_session(datetime(2026, 12, 28, hour, minute, tzinfo=timezone.utc))


@pytest.mark.parametrize(
    ("arguments", "action"), [([], "preview"), (["--submit"], "submit"), (["--status"], "status")]
)
def test_only_the_submit_flag_submits(monkeypatch, arguments, action):
    seen = []
    monkeypatch.setattr("sys.argv", ["paper_order.py", *arguments])
    monkeypatch.setattr(paper_order, "load_dotenv", lambda path: None)
    monkeypatch.setattr(paper_order, "IB", FakeIB)
    monkeypatch.setattr(paper_order, "run", lambda ib, chosen: seen.append(chosen) or 0)
    assert paper_order.main() == 0
    assert seen == [action]
