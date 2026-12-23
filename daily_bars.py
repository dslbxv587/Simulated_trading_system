"""Read completed SPY daily closes from Yahoo Finance."""

import math
import sys
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import exchange_calendars
import yfinance as yf

SYMBOL = "SPY"
MIN_SESSIONS = 200
# Early enough to have a 200-session average when a backtest starts in 2015.
HISTORY_START = "2014-01-01"
MARKET_TIMEZONE = ZoneInfo("America/New_York")
# Today's bar is ignored until an hour after the regular close.
BAR_READY_TIME = time(17, 0)


class PriceDataError(RuntimeError):
    """The downloaded prices are not safe to use."""


def last_completed_date(now):
    """Return the latest calendar date whose bar should be final.

    `now` must be timezone-aware. The date may be a weekend or a holiday.
    """
    now = now.astimezone(MARKET_TIMEZONE)
    if now.time() < BAR_READY_TIME:
        return now.date() - timedelta(days=1)
    return now.date()


def completed_closes(closes, now):
    """Drop today's bar while the session may still be in progress."""
    return closes[closes.index.date <= last_completed_date(now)]


def validate_closes(closes):
    """Reject short, unordered, duplicated or invalid price series."""
    if len(closes) < MIN_SESSIONS:
        raise PriceDataError(f"Need {MIN_SESSIONS} daily closes, got {len(closes)}.")
    if not (closes.index.is_monotonic_increasing and closes.index.is_unique):
        raise PriceDataError("Dates must be unique and in ascending order.")
    for date, close in closes.items():
        if not math.isfinite(close) or close <= 0:
            raise PriceDataError(f"Missing or invalid close on {date:%Y-%m-%d}.")


def validate_sessions(closes, start, now):
    """Require exactly one close for every completed NYSE session since `start`."""
    calendar = exchange_calendars.get_calendar("XNYS")
    sessions = calendar.sessions_in_range(start, last_completed_date(now).isoformat())
    expected = set(sessions.date)
    actual = set(closes.index.date)
    missing = expected - actual
    if missing:
        raise PriceDataError(
            f"Missing {len(missing)} trading session(s), latest {max(missing)}."
        )
    unexpected = actual - expected
    if unexpected:
        raise PriceDataError(f"Unexpected close on {max(unexpected)}, not a session.")


def fetch_spy_closes(now=None):
    """Return dividend- and split-adjusted closes, oldest first."""
    now = now or datetime.now(MARKET_TIMEZONE)
    bars = yf.Ticker(SYMBOL).history(
        start=HISTORY_START, interval="1d", auto_adjust=True
    )
    if bars.empty:
        raise PriceDataError("Yahoo Finance returned no SPY data.")
    closes = completed_closes(bars["Close"], now)
    validate_closes(closes)
    validate_sessions(closes, HISTORY_START, now)
    return closes


def main():
    try:
        closes = fetch_spy_closes()
    except PriceDataError as error:
        print(f"Price data check failed: {error}", file=sys.stderr)
        return 1
    print(f"{SYMBOL}: {len(closes)} completed sessions")
    print(f"First bar: {closes.index[0]:%Y-%m-%d}")
    print(f"Last bar: {closes.index[-1]:%Y-%m-%d}, close {closes.iloc[-1]:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
