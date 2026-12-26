import numpy as np
import pandas as pd
import pytest
from trading_india.science import cv, kalman, labels, portfolio, regime, volatility


def test_triple_barrier_hits_the_profit_take_first():
    idx = pd.bdate_range("2024-01-01", periods=12)
    close = pd.Series([100, 101, 103, 110, 90, 90, 90, 90, 90, 90, 90, 90], index=idx, dtype=float)
    vol = pd.Series(0.02, index=idx)              # width = 0.02*sqrt(10) ≈ 6.3%
    out = labels.triple_barrier(close, vol, horizon=10, pt_mult=1.0, sl_mult=1.0)
    assert out["label"].iloc[0] == 1
    assert out["t1"].iloc[0] == idx[3]
    assert out["ret"].iloc[0] == pytest.approx(0.10)


def test_purged_kfold_never_trains_on_overlapping_labels():
    t0 = pd.Series(pd.bdate_range("2020-01-01", periods=200))
    t1 = t0 + pd.Timedelta(days=14)
    for train, test in cv.PurgedKFold(n_splits=5, embargo_pct=0.02).split(t0, t1):
        lo, hi = t0.iloc[test].min(), t0.iloc[test].max()
        overlap = (t0.iloc[train] <= hi) & (t1.iloc[train] >= lo)
        assert not overlap.any()
        assert len(set(train) & set(test)) == 0


def test_expanding_refits_are_causal():
    d = pd.bdate_range("2020-01-01", periods=700)
    for until, p_from, p_to in cv.expanding_refits(d, min_train=504, every=63):
        assert until < p_from <= p_to


def test_garch_recovers_persistence():
    rng = np.random.default_rng(7)
    n, omega, alpha, beta = 4000, 2e-6, 0.08, 0.90
    e, s2 = np.zeros(n), omega / (1 - alpha - beta)
    for t in range(n):
        e[t] = np.sqrt(s2) * rng.standard_normal()
        s2 = omega + alpha * e[t] ** 2 + beta * s2
    g = volatility.fit_garch(e)
    assert 0.9 < g.persistence < 1.0
    assert g.alpha == pytest.approx(alpha, abs=0.05)


def test_kalman_recovers_a_constant_hedge_ratio():
    rng = np.random.default_rng(8)
    x = pd.Series(np.cumsum(rng.normal(0, 0.01, 1500)) + 7.0)
    y = 0.8 * x + 0.5 + pd.Series(rng.normal(0, 0.005, 1500))
    kf = kalman.hedge_ratio(y, x)
    assert kf["beta"].iloc[-200:].mean() == pytest.approx(0.8, abs=0.1)


def test_hrp_weights_are_positive_and_sum_to_one():
    rng = np.random.default_rng(9)
    r = pd.DataFrame(rng.normal(0, 0.01, (500, 5)), columns=list("abcde"))
    r["e"] = r["a"] + rng.normal(0, 0.001, 500)     # a near-duplicate shares its cluster's weight
    w = portfolio.hrp(r)
    assert w.sum() == pytest.approx(1.0)
    assert (w > 0).all()
    assert w["a"] + w["e"] < 0.5


def test_regimes_are_causal_under_truncation(panel):
    full = regime.causal_regimes(panel.benchmark, min_train=504, every=63)
    cut = panel.benchmark.index[800]
    part = regime.causal_regimes(panel.benchmark.loc[:cut], min_train=504, every=63)
    common = part.index[part.index <= cut - pd.Timedelta(days=100)]
    pd.testing.assert_frame_equal(full.loc[common], part.loc[common])
