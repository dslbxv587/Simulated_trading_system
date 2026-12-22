"""Trading signal for SPY. Pure functions only: no network, files or clock."""

from statistics import mean

WINDOW = 200


def should_hold_spy(closes):
    """Return True to hold SPY, or False to hold cash.

    `closes` is a pandas Series of closing prices, oldest first. It ends with
    the decision day, so the function never sees later prices.

    Raise ValueError if there are fewer than WINDOW prices.
    """
    if len(closes) < WINDOW:
        raise ValueError(f"Need at least {WINDOW} closing prices, got {len(closes)}.")

    # A flat price series must not trigger a signal from rounding in the sum.
    average = mean(closes.iloc[-WINDOW:])
    return bool(closes.iloc[-1] > average)
