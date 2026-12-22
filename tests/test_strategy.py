"""Tests for the 200-session moving-average signal."""

import pandas as pd
import pytest

from strategy import should_hold_spy


def make_closes(prices):
    dates = pd.bdate_range(end="2026-12-21", periods=len(prices))
    return pd.Series(prices, index=dates, dtype=float)


@pytest.mark.parametrize(
    ("last_price", "expected"),
    [(101, True), (99, False), (100, False)],
    ids=["above", "below", "equal"],
)
def test_holds_only_strictly_above_the_average(last_price, expected):
    assert should_hold_spy(make_closes([100] * 199 + [last_price])) == expected


def test_prices_older_than_200_sessions_are_ignored():
    # The 10,000 is session 201 counting back, so it must not raise the average.
    assert should_hold_spy(make_closes([10_000] + [100] * 199 + [101])) == True  # noqa: E712


def test_the_oldest_of_the_200_sessions_is_included():
    # The 10,000 is session 200 counting back, so it must raise the average.
    assert should_hold_spy(make_closes([10_000] + [100] * 198 + [101])) == False  # noqa: E712


def test_fewer_than_200_prices_are_rejected():
    with pytest.raises(ValueError):
        should_hold_spy(make_closes([100] * 199))


def test_input_is_not_modified():
    closes = make_closes([100] * 199 + [101])
    original = closes.copy()
    should_hold_spy(closes)
    pd.testing.assert_series_equal(closes, original)
