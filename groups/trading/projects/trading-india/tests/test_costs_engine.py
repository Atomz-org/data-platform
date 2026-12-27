import numpy as np
import pandas as pd
import pytest
from trading_india.backtest import costs, engine


def test_delivery_round_trip_is_about_22_bps_before_slippage():
    c = costs.load("delivery")
    statutory = c.buy_rate + c.sell_rate
    assert 0.0020 < statutory < 0.0024          # STT 0.1% x2 + stamp + exchange + GST
    assert c.round_trip == pytest.approx(statutory + 2 * c.slippage)
    assert c.dp_charge_inr > 0


def test_futures_are_cheaper_than_delivery_and_have_no_dp_charge():
    f, d = costs.load("futures"), costs.load("delivery")
    assert f.round_trip < d.round_trip
    assert f.dp_charge_inr == 0
    assert f.product == "futures"


def test_scaled_multiplies_every_proportional_cost():
    c = costs.load()
    s = c.scaled(2.0)
    assert s.buy_rate == pytest.approx(2 * c.buy_rate)
    assert s.sell_rate == pytest.approx(2 * c.sell_rate)
    assert s.slippage == pytest.approx(2 * c.slippage)


def _toy():
    idx = pd.bdate_range("2024-01-01", periods=5)
    open_ = pd.DataFrame({"A": [100, 110, 121, 121, 121]}, index=idx, dtype=float)
    close = pd.DataFrame({"A": [105, 115, 121, 121, 121]}, index=idx, dtype=float)
    return idx, open_, close


def test_weight_decided_at_close_trades_at_next_open():
    idx, open_, close = _toy()
    w = pd.DataFrame({"A": [0, 1, 1, 1, 1]}, index=idx, dtype=float)   # decided at close of day 1
    r = engine.run(w, open_, close, costs.zero())
    # day 1 itself earns nothing; day 2 earns only the intraday move open->close
    assert r.returns.iloc[1] == 0
    assert r.returns.iloc[2] == pytest.approx(121 / 121 - 1)
    assert r.gross.iloc[2] == pytest.approx(close.iloc[2, 0] / open_.iloc[2, 0] - 1)
    # day 3 is the first day that also carries the overnight gap
    assert r.gross.iloc[3] == pytest.approx((121 / 121 - 1) + (121 / 121 - 1))


def test_no_trade_on_the_decision_day_and_costs_on_execution_day():
    idx, open_, close = _toy()
    w = pd.DataFrame({"A": [0, 1, 1, 0, 0]}, index=idx, dtype=float)
    r = engine.run(w, open_, close, costs.load())
    assert r.costs.iloc[1] == 0          # decided, not yet traded
    assert r.costs.iloc[2] > 0           # bought at the open of day 2
    assert r.costs.iloc[4] > 0           # sold at the open of day 4
    assert r.trades == 2


def test_long_only_clips_shorts_and_gross_never_exceeds_one():
    idx, open_, close = _toy()
    w = pd.DataFrame({"A": [-1, -1, 2, 2, 2]}, index=idx, dtype=float)
    r = engine.run(w, open_, close, costs.zero(), long_only=True)
    assert (r.weights["A"] >= 0).all()
    assert (r.weights.abs().sum(axis=1) <= 1 + 1e-9).all()


def test_rebalance_mask_marks_last_session_of_each_period():
    idx = pd.bdate_range("2024-01-01", "2024-03-31")
    m = engine.rebalance_mask(idx, "M")
    assert list(idx[m].month) == [1, 2, 3]
    assert idx[m][0] == pd.Timestamp("2024-01-31")
    held = engine.hold_between_rebalances(
        pd.DataFrame({"A": np.arange(len(idx), dtype=float)}, index=idx), "M")
    assert held.loc["2024-02-15", "A"] == held.loc["2024-01-31", "A"]
