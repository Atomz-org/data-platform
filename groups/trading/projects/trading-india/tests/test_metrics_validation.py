import numpy as np
import pandas as pd
import pytest
from trading_india.backtest import metrics, validation


def test_max_drawdown_of_a_known_path():
    r = pd.Series([0.10, -0.50, 0.20])
    assert metrics.max_drawdown(r) == pytest.approx(-0.5)


def test_sharpe_sign_and_scale():
    rng = np.random.default_rng(0)
    r = pd.Series(rng.normal(0.001, 0.01, 2520))
    s = metrics.sharpe(r)
    assert 1.0 < s < 2.5               # ~0.1/0.01*sqrt(252)/10 ≈ 1.6
    assert metrics.sharpe(-r) == pytest.approx(-s)


def test_psr_rises_with_sharpe():
    rng = np.random.default_rng(1)
    noise = rng.normal(0, 0.01, 1000)
    weak, strong = pd.Series(noise + 0.0002), pd.Series(noise + 0.001)
    assert metrics.probabilistic_sharpe(strong) > metrics.probabilistic_sharpe(weak)
    assert 0 <= metrics.probabilistic_sharpe(weak) <= 1


def test_expected_max_sharpe_grows_with_trials():
    srs = np.random.default_rng(2).normal(0, 0.03, 50)
    assert metrics.expected_max_sharpe(srs, n_trials=50) > metrics.expected_max_sharpe(srs, n_trials=5)


def test_deflated_sharpe_penalises_many_trials():
    rng = np.random.default_rng(3)
    r = pd.Series(rng.normal(0.0006, 0.01, 1500))
    trials = list(rng.normal(0, 0.02, 40))
    assert metrics.deflated_sharpe(r, trials[:3], n_trials=3) > metrics.deflated_sharpe(r, trials, n_trials=40)


def test_pbo_is_high_for_pure_noise_and_low_for_a_real_winner():
    rng = np.random.default_rng(4)
    noise = rng.normal(0, 0.01, (1000, 8))
    assert metrics.pbo_cscv(noise, n_blocks=8) > 0.25
    winner = noise.copy()
    winner[:, 0] += 0.003
    assert metrics.pbo_cscv(winner, n_blocks=8) < 0.1


def test_split_windows_holds_out_the_latest_fifth():
    idx = pd.bdate_range("2016-01-01", periods=1000)
    w = validation.split_windows(idx, 0.2)
    assert w.dev_end < w.holdout_start
    assert pd.Timestamp(w.holdout_start) == idx[800]


def test_neighbours_and_grid():
    g = {"a": [1, 2, 3], "b": [10, 20]}
    assert len(validation.grid(g)) == 6
    nb = validation.neighbours({"a": 2, "b": 10}, g)
    assert {"a": 1, "b": 10} in nb and {"a": 3, "b": 10} in nb and {"a": 2, "b": 20} in nb


def test_stationary_bootstrap_keeps_length():
    r = pd.Series(np.random.default_rng(5).normal(0, 0.01, 300))
    samples = validation.stationary_bootstrap(r, n_samples=20, mean_block=10)
    assert len(samples) == 20
    assert all(len(s) == len(r) for s in samples)
