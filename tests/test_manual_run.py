"""Offline tests for the manual run. No network or Gateway is needed."""

import json

import pandas as pd
import pytest

import manual_run
from daily_bars import PriceDataError


def make_closes(last_price):
    dates = pd.bdate_range(end="2026-12-21", periods=200)
    return pd.Series([100.0] * 199 + [last_price], index=dates)


def read_log(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.fixture
def log_path(tmp_path):
    return tmp_path / "logs" / "decisions.jsonl"


@pytest.mark.parametrize(
    ("last_price", "average", "target"), [(102.0, 100.01, "SPY"), (98.0, 99.99, "CASH")]
)
def test_valid_data_logs_the_decision(monkeypatch, log_path, last_price, average, target):
    monkeypatch.setattr(manual_run, "fetch_spy_closes", lambda: make_closes(last_price))
    manual_run.run(log_path)
    [record] = read_log(log_path)
    assert record.pop("run_at").endswith("+00:00")
    assert record == {
        "status": "ok",
        "symbol": "SPY",
        "session": "2026-12-21",
        "close": last_price,
        "average": average,
        "target": target,
    }


def test_bad_data_logs_the_reason_without_a_target(monkeypatch, log_path):
    def fetch():
        raise PriceDataError("Invalid close on 2026-12-22.")

    monkeypatch.setattr(manual_run, "fetch_spy_closes", fetch)
    manual_run.run(log_path)
    [record] = read_log(log_path)
    assert record["status"] == "rejected"
    assert "2026-12-22" in record["reason"]
    assert "target" not in record


def test_unexpected_error_is_logged_and_still_raised(monkeypatch, log_path):
    def fetch():
        raise ConnectionError("offline")

    monkeypatch.setattr(manual_run, "fetch_spy_closes", fetch)
    with pytest.raises(ConnectionError):
        manual_run.run(log_path)
    [record] = read_log(log_path)
    assert record["status"] == "error"
    assert "target" not in record


def test_each_run_appends_one_line(monkeypatch, log_path):
    monkeypatch.setattr(manual_run, "fetch_spy_closes", lambda: make_closes(102.0))
    manual_run.run(log_path)
    manual_run.run(log_path)
    assert len(read_log(log_path)) == 2


@pytest.mark.parametrize(("status", "code"), [("ok", 0), ("rejected", 1)])
def test_exit_code_reports_rejected_runs(monkeypatch, status, code):
    monkeypatch.setattr(manual_run, "run", lambda: {"status": status})
    assert manual_run.main() == code
