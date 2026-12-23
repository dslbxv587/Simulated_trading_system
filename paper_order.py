"""One-share SPY market-on-open test for the IBKR paper account.

Preview only unless --submit is given. Separate from the strategy signal.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import exchange_calendars
import pandas as pd
from dotenv import load_dotenv
from ib_async import IB, MarketOrder

from check_connection import AccountCheckError, connect_paper, spy_contract
from manual_run import append_log

PROJECT = Path(__file__).parent
LOG_PATH = PROJECT / "logs" / "orders.jsonl"
KILL_PATH = PROJECT / "KILL"
SYMBOL = "SPY"
SIDE = "BUY"
QUANTITY = 1
OPEN_MARGIN = timedelta(minutes=15)
STATUS_TIMEOUT_SECONDS = 15
ACCEPTED = {"PreSubmitted", "Submitted", "Filled"}
REJECTED = {"Inactive", "Cancelled", "ApiCancelled"}


class OrderBlocked(RuntimeError):
    """A check failed, so no order may be sent."""


def check_kill_switch(kill_path=KILL_PATH):
    if kill_path.exists() or os.environ.get("TRADING_DISABLED") == "1":
        raise OrderBlocked("The kill switch is on.")


def target_session(now):
    """Return the date of the next opening auction, or block during the session."""
    calendar = exchange_calendars.get_calendar("XNYS")
    now = pd.Timestamp(now).tz_convert("UTC")
    if calendar.is_open_on_minute(now):
        raise OrderBlocked("The market is open. Submit after the close.")
    next_open = calendar.next_open(now)
    if next_open - now < OPEN_MARGIN:
        raise OrderBlocked("Too close to the open. Submit after today's close.")
    return next_open.date().isoformat()


def order_ref(session):
    return f"TEST-{session}-{SYMBOL}-{SIDE}"


def read_events(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def log_event(path, event, ref, **details):
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    append_log({"at": at, "event": event, "order_ref": ref, **details}, path)


def check_log(path, ref):
    """Allow a retry only when the last attempt was definitely rejected."""
    events = [item["event"] for item in read_events(path) if item["order_ref"] == ref]
    if events and events[-1] != "rejected":
        raise OrderBlocked(f"{ref} is already in the log as '{events[-1]}'.")


def find_at_broker(ib, ref):
    """Return the open-order statuses and the fills that carry `ref`."""
    statuses = [
        trade.orderStatus.status
        for trade in ib.reqAllOpenOrders()
        if trade.order.orderRef == ref and trade.orderStatus.status not in REJECTED
    ]
    fills = [fill for fill in ib.reqExecutions() if fill.execution.orderRef == ref]
    return statuses, fills


def check_broker(ib, ref):
    statuses, fills = find_at_broker(ib, ref)
    if statuses or fills:
        raise OrderBlocked(f"IBKR already has an order with reference {ref}.")


def submit_order(ib, account, contract, ref, path):
    """Log the intent, send one share, then log what the Gateway reported."""
    order = MarketOrder(SIDE, QUANTITY, tif="OPG", orderRef=ref, account=account)
    # Logged first, so a crash during submission blocks an automatic retry.
    log_event(
        path, "submitting", ref, symbol=SYMBOL, side=SIDE, quantity=QUANTITY, type="MOO"
    )
    trade = ib.placeOrder(contract, order)
    for _ in range(STATUS_TIMEOUT_SECONDS):
        ib.sleep(1)
        if trade.orderStatus.status in ACCEPTED | REJECTED:
            # A rejection can arrive just after an early acceptance.
            ib.sleep(2)
            break
    status = trade.orderStatus.status
    event = (
        "submitted" if status in ACCEPTED else "rejected" if status in REJECTED else "unknown"
    )
    messages = [entry.message for entry in trade.log if entry.message]
    reason = " | ".join(messages).replace(account, "DU***")
    log_event(
        path, event, ref, status=status, perm_id=trade.orderStatus.permId, reason=reason
    )
    return event, status, reason


def report_status(ib, path):
    """Look up the last logged order at IBKR and log a fill once."""
    events = read_events(path)
    if not events:
        print("No order in the log.")
        return
    ref = events[-1]["order_ref"]
    statuses, fills = find_at_broker(ib, ref)
    print(f"{ref}: open orders {statuses or 'none'}, fills {len(fills)}")
    logged = any(e["event"] == "filled" and e["order_ref"] == ref for e in events)
    for fill in fills:
        shares, price = float(fill.execution.shares), float(fill.execution.price)
        filled_at = fill.execution.time.isoformat()
        print(f"Filled {shares:g} at {price:.2f}, {filled_at}")
        if not logged:
            log_event(path, "filled", ref, shares=shares, price=price, filled_at=filled_at)


def run(ib, action, now=None, path=LOG_PATH, kill_path=KILL_PATH):
    """Run every check in order. Only action='submit' can send an order."""
    connection = os.environ["IB_HOST"], int(os.environ["IB_PORT"]), os.environ.get("IB_ACCOUNT")
    if action == "status":
        connect_paper(ib, *connection)
        report_status(ib, path)
        return 0
    check_kill_switch(kill_path)
    ref = order_ref(target_session(now or datetime.now(timezone.utc)))
    check_log(path, ref)
    account = connect_paper(ib, *connection, readonly=action != "submit")
    check_broker(ib, ref)
    contract = spy_contract(ib)
    print(f"Paper account verified. {SIDE} {QUANTITY} {SYMBOL}, market on open, {ref}")
    if action != "submit":
        print("Preview only. Nothing was sent.")
        return 0
    event, status, reason = submit_order(ib, account, contract, ref, path)
    print(f"Order {event}: {status}. {reason}".rstrip())
    return 0 if event == "submitted" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--submit", action="store_true", help="send the paper order")
    group.add_argument("--status", action="store_true", help="look up the last order")
    args = parser.parse_args()
    action = "submit" if args.submit else "status" if args.status else "preview"
    load_dotenv(PROJECT / ".env")
    ib = IB()
    try:
        return run(ib, action)
    except (AccountCheckError, OrderBlocked) as error:
        print(f"Blocked: {error}", file=sys.stderr)
        return 1
    finally:
        ib.disconnect()


if __name__ == "__main__":
    sys.exit(main())
