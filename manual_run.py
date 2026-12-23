"""Manual SPY run: read prices, decide, write one log line. Never submits orders."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from daily_bars import SYMBOL, PriceDataError, fetch_spy_closes
from strategy import WINDOW, should_hold_spy

LOG_PATH = Path(__file__).parent / "logs" / "decisions.jsonl"


def make_decision(closes):
    """Describe the signal for the last completed session in `closes`."""
    return {
        "status": "ok",
        "symbol": SYMBOL,
        "session": closes.index[-1].date().isoformat(),
        "close": round(float(closes.iloc[-1]), 4),
        "average": round(float(mean(closes.iloc[-WINDOW:])), 4),
        "target": SYMBOL if should_hold_spy(closes) else "CASH",
    }


def append_log(record, path):
    """Add one JSON line and keep all earlier lines."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as log:
        log.write(json.dumps(record) + "\n")


def run(log_path=LOG_PATH):
    """Run once and log exactly one line, including when the run fails."""
    started = {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        record = started | make_decision(fetch_spy_closes())
    except PriceDataError as error:
        record = started | {"status": "rejected", "reason": str(error)}
    except Exception as error:
        reason = f"{type(error).__name__}: {error}"
        append_log(started | {"status": "error", "reason": reason}, log_path)
        raise
    append_log(record, log_path)
    return record


def main():
    record = run()
    print(json.dumps(record, indent=2))
    return 0 if record["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
