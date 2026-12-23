"""Offline tests for SPY daily closes. No network access is needed."""

from datetime import datetime

import pandas as pd
import pytest

import daily_bars
from daily_bars import MARKET_TIMEZONE, PriceDataError, completed_closes, validate_closes


def make_closes(count=200, end="2026-12-21"):
    dates = pd.bdate_range(end=end, periods=count, tz=MARKET_TIMEZONE)
    return pd.Series([100.0 + i for i in range(count)], index=dates)


@pytest.mark.parametrize(
    ("hour", "expected_day"), [(12, 18), (16, 18), (17, 21)]
)
def test_todays_bar_is_used_only_after_the_close(hour, expected_day):
    now = datetime(2026, 12, 21, hour, tzinfo=MARKET_TIMEZONE)
    assert completed_closes(make_closes(), now).index[-1].day == expected_day


def test_cutoff_uses_new_york_time():
    # 08:00 on 22 December in Shanghai is 19:00 on 21 December in New York.
    now = pd.Timestamp("2026-12-22 08:00", tz="Asia/Shanghai").to_pydatetime()
    assert completed_closes(make_closes(), now).index[-1].day == 21


def test_valid_closes_pass():
    validate_closes(make_closes())


def test_too_few_sessions_are_rejected():
    with pytest.raises(PriceDataError):
        validate_closes(make_closes(199))


@pytest.mark.parametrize("bad", [0.0, -1.0, float("nan"), float("inf")])
def test_invalid_prices_are_rejected(bad):
    closes = make_closes()
    closes.iloc[50] = bad
    with pytest.raises(PriceDataError, match=f"{closes.index[50]:%Y-%m-%d}"):
        validate_closes(closes)


def test_unordered_or_duplicate_dates_are_rejected():
    closes = make_closes()
    with pytest.raises(PriceDataError):
        validate_closes(closes.iloc[::-1])
    with pytest.raises(PriceDataError):
        validate_closes(pd.concat([closes, closes.iloc[-1:]]))


def test_empty_download_is_rejected(monkeypatch):
    class EmptyTicker:
        def __init__(self, symbol):
            pass

        def history(self, **kwargs):
            return pd.DataFrame()

    monkeypatch.setattr(daily_bars.yf, "Ticker", EmptyTicker)
    with pytest.raises(PriceDataError):
        daily_bars.fetch_spy_closes()
