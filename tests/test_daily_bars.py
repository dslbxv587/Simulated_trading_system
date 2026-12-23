"""Offline tests for SPY daily closes. No network access is needed."""

from datetime import datetime

import exchange_calendars
import pandas as pd
import pytest

import daily_bars
from daily_bars import (
    MARKET_TIMEZONE,
    PriceDataError,
    completed_closes,
    validate_closes,
    validate_sessions,
)


@pytest.fixture(autouse=True)
def temporary_cache(monkeypatch, tmp_path):
    monkeypatch.setattr(daily_bars, "CACHE_PATH", tmp_path / "cache" / "prices.sqlite")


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


START = "2026-01-02"


def make_session_closes(end):
    sessions = exchange_calendars.get_calendar("XNYS").sessions_in_range(START, end)
    return pd.Series(100.0, index=sessions.tz_localize(MARKET_TIMEZONE))


def new_york(day, hour):
    return datetime(2026, 12, day, hour, tzinfo=MARKET_TIMEZONE)


@pytest.mark.parametrize(
    ("now", "last_session"),
    [
        (new_york(22, 12), "2026-12-21"),
        (new_york(22, 17), "2026-12-22"),
        (new_york(20, 12), "2026-12-18"),
        (new_york(24, 17), "2026-12-24"),
        (new_york(25, 18), "2026-12-24"),
        (new_york(28, 9), "2026-12-24"),
    ],
    ids=["intraday", "after-close", "weekend", "early-close", "holiday", "after-holiday"],
)
def test_current_data_passes(now, last_session):
    validate_sessions(make_session_closes(last_session), START, now)


def test_absent_latest_bar_is_rejected():
    with pytest.raises(PriceDataError, match="latest 2026-12-22"):
        validate_sessions(make_session_closes("2026-12-21"), START, new_york(22, 17))


def test_gap_in_history_is_rejected():
    closes = make_session_closes("2026-12-21")
    with pytest.raises(PriceDataError, match=f"{closes.index[50]:%Y-%m-%d}"):
        validate_sessions(closes.drop(closes.index[50]), START, new_york(22, 12))


def test_bar_on_a_holiday_is_rejected():
    closes = make_session_closes("2026-12-24")
    closes[pd.Timestamp("2026-12-25", tz=MARKET_TIMEZONE)] = 100.0
    with pytest.raises(PriceDataError, match="2026-12-25"):
        validate_sessions(closes, START, new_york(25, 18))


def test_fetch_rejects_an_absent_latest_bar(monkeypatch):
    class StaleTicker:
        def __init__(self, symbol):
            pass

        def history(self, **kwargs):
            return pd.DataFrame({"Close": make_session_closes("2026-12-21")})

    monkeypatch.setattr(daily_bars.yf, "Ticker", StaleTicker)
    monkeypatch.setattr(daily_bars, "HISTORY_START", START)
    assert len(daily_bars.fetch_spy_closes(new_york(22, 12))) >= 200
    with pytest.raises(PriceDataError, match="latest 2026-12-22"):
        daily_bars.fetch_spy_closes(new_york(22, 17))


@pytest.fixture
def yahoo(monkeypatch):
    """A fake Yahoo Finance that counts requests."""

    class Yahoo:
        requests = 0
        closes = make_session_closes("2026-12-21") + 0.123456789
        error = None

        def __init__(self, symbol):
            pass

        def history(self, **kwargs):
            Yahoo.requests += 1
            if Yahoo.error:
                raise Yahoo.error
            return pd.DataFrame({"Close": Yahoo.closes})

    monkeypatch.setattr(daily_bars.yf, "Ticker", Yahoo)
    monkeypatch.setattr(daily_bars, "HISTORY_START", START)
    return Yahoo


def test_second_run_is_offline_and_identical(yahoo):
    first = daily_bars.fetch_spy_closes(new_york(22, 12))
    yahoo.error = ConnectionError("offline")
    second = daily_bars.fetch_spy_closes(new_york(22, 13))
    assert yahoo.requests == 1
    pd.testing.assert_series_equal(
        first, second, check_names=False, check_freq=False, check_index_type=False
    )


def test_new_session_downloads_again_and_replaces_old_prices(yahoo):
    daily_bars.fetch_spy_closes(new_york(22, 12))
    yahoo.closes = make_session_closes("2026-12-22") * 0.5
    closes = daily_bars.fetch_spy_closes(new_york(22, 17))
    assert yahoo.requests == 2
    assert daily_bars.fetch_spy_closes(new_york(22, 18)).equals(closes)
    assert yahoo.requests == 2
    assert set(closes) == {50.0}


def test_old_cache_is_never_used_when_the_download_fails(yahoo):
    daily_bars.fetch_spy_closes(new_york(22, 12))
    yahoo.error = daily_bars.YFRateLimitError()
    with pytest.raises(PriceDataError, match="limiting requests"):
        daily_bars.fetch_spy_closes(new_york(22, 17))


def test_rejected_download_is_not_saved(yahoo):
    yahoo.closes.iloc[-1] = float("nan")
    with pytest.raises(PriceDataError, match="2026-12-21"):
        daily_bars.fetch_spy_closes(new_york(22, 12))
    assert not daily_bars.CACHE_PATH.exists()
