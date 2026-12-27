import numpy as np
from trading_india.sources import synthetic


def test_same_seed_same_market(instruments, market):
    again = synthetic.simulate(instruments, end=market.dates[-1].date())
    assert market.bars.equals(again.bars)
    assert market.index_bars.equals(again.index_bars)


def test_sessions_skip_weekends_and_national_holidays(market):
    d = market.dates
    assert (d.day_of_week < 5).all()
    for month, day in ((1, 26), (8, 15), (10, 2)):
        assert not ((d.month == month) & (d.day == day)).any()


def test_bars_are_internally_consistent(market):
    b = market.bars
    assert (b["high"] >= b[["open", "close"]].max(axis=1) - 1e-9).all()
    assert (b["low"] <= b[["open", "close"]].min(axis=1) + 1e-9).all()
    assert (b["volume"] > 0).all()
    assert set(market.index_bars["index_code"]) >= {"NIFTY50", "INDIAVIX"}
    assert np.isfinite(b["adj_close"]).all()
