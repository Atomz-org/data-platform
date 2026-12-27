"""Performance statistics, including the ones that correct for luck.

The headline numbers (Sharpe, Sortino, Calmar, drawdown) say how a backtest
looked. The selection-bias numbers say how much of that look survives the fact
that it was the best of many tries:

* **PSR** — Probabilistic Sharpe Ratio (Bailey & López de Prado, 2012): the
  probability the true Sharpe exceeds a benchmark, given track length, skew and
  fat tails.
* **DSR** — Deflated Sharpe Ratio (Bailey & López de Prado, 2014): PSR against
  the Sharpe you would expect from the *best of N* unskilled trials. N comes
  from the append-only research ledger, so every try the desk ever made raises
  the bar for the next one. That is what makes the loop honest.
* **PBO** — Probability of Backtest Overfitting via combinatorially symmetric
  cross-validation (Bailey, Borwein, López de Prado & Zhu, 2014).

Per-period statistics are not annualised unless the name says so.
"""

from __future__ import annotations

import math
from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats

PERIODS = 252
EULER_GAMMA = 0.5772156649015329


def _clean(r: pd.Series | np.ndarray) -> np.ndarray:
    a = np.asarray(r, dtype=float)
    return a[np.isfinite(a)]


def sharpe(r, rf_annual: float = 0.0, periods: int = PERIODS) -> float:
    """Annualised Sharpe ratio."""
    a = _clean(r) - rf_annual / periods
    sd = a.std(ddof=1) if a.size > 1 else 0.0
    return float(a.mean() / sd * math.sqrt(periods)) if sd > 0 else 0.0


def sharpe_per_period(r, rf_annual: float = 0.0, periods: int = PERIODS) -> float:
    return sharpe(r, rf_annual, periods) / math.sqrt(periods)


def sortino(r, rf_annual: float = 0.0, periods: int = PERIODS) -> float:
    a = _clean(r) - rf_annual / periods
    downside = np.sqrt(np.mean(np.minimum(a, 0.0) ** 2)) if a.size else 0.0
    return float(a.mean() / downside * math.sqrt(periods)) if downside > 0 else 0.0


def equity_curve(r) -> np.ndarray:
    return np.cumprod(1.0 + _clean(r))


def max_drawdown(r) -> float:
    """Worst peak-to-trough fall, as a negative fraction (-0.25 = -25%)."""
    eq = equity_curve(r)
    if eq.size == 0:
        return 0.0
    peak = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    return float((eq / peak - 1.0).min())


def cagr(r, periods: int = PERIODS) -> float:
    eq = equity_curve(r)
    if eq.size == 0 or eq[-1] <= 0:
        return -1.0 if eq.size else 0.0
    return float(eq[-1] ** (periods / eq.size) - 1.0)


def calmar(r, periods: int = PERIODS) -> float:
    mdd = max_drawdown(r)
    return float(cagr(r, periods) / abs(mdd)) if mdd < 0 else 0.0


def volatility(r, periods: int = PERIODS) -> float:
    a = _clean(r)
    return float(a.std(ddof=1) * math.sqrt(periods)) if a.size > 1 else 0.0


def hit_rate(r) -> float:
    a = _clean(r)
    active = a[a != 0]
    return float((active > 0).mean()) if active.size else 0.0


def information_ratio(r, benchmark, periods: int = PERIODS) -> float:
    df = pd.concat([pd.Series(r), pd.Series(benchmark)], axis=1).dropna()
    if len(df) < 2:
        return 0.0
    active = df.iloc[:, 0] - df.iloc[:, 1]
    sd = active.std(ddof=1)
    return float(active.mean() / sd * math.sqrt(periods)) if sd > 0 else 0.0


def beta(r, benchmark) -> float:
    df = pd.concat([pd.Series(r), pd.Series(benchmark)], axis=1).dropna()
    if len(df) < 3:
        return 0.0
    var = df.iloc[:, 1].var(ddof=1)
    return float(df.iloc[:, 0].cov(df.iloc[:, 1]) / var) if var > 0 else 0.0


# ------------------------------------------------------- selection bias ----
def probabilistic_sharpe(r, sr_benchmark: float = 0.0) -> float:
    """PSR: P(true per-period SR > sr_benchmark). Both per-period, not annualised."""
    a = _clean(r)
    n = a.size
    if n < 3 or a.std(ddof=1) == 0:
        return 0.0
    sr = a.mean() / a.std(ddof=1)
    skew = stats.skew(a, bias=False)
    kurt = stats.kurtosis(a, fisher=False, bias=False)  # normal = 3
    denom = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr ** 2
    if denom <= 0:
        return 0.0
    return float(stats.norm.cdf((sr - sr_benchmark) * math.sqrt(n - 1) / math.sqrt(denom)))


def expected_max_sharpe(trial_srs: list[float] | np.ndarray, n_trials: int | None = None) -> float:
    """E[max SR] of N unskilled trials, per period (the DSR's benchmark).

    `trial_srs` are the per-period Sharpe ratios of every trial; their variance
    scales the bar. `n_trials` defaults to their count.
    """
    srs = _clean(np.asarray(trial_srs, dtype=float))
    n = int(n_trials if n_trials is not None else srs.size)
    if n <= 1 or srs.size < 2:
        return 0.0
    sd = srs.std(ddof=1)
    z1 = stats.norm.ppf(1.0 - 1.0 / n)
    z2 = stats.norm.ppf(1.0 - 1.0 / (n * math.e))
    return float(sd * ((1.0 - EULER_GAMMA) * z1 + EULER_GAMMA * z2))


def deflated_sharpe(r, trial_srs, n_trials: int | None = None) -> float:
    """DSR: PSR against the expected best-of-N Sharpe. In [0, 1]."""
    return probabilistic_sharpe(r, expected_max_sharpe(trial_srs, n_trials))


def pbo_cscv(matrix: pd.DataFrame | np.ndarray, n_blocks: int = 10) -> float:
    """Probability of Backtest Overfitting by CSCV.

    `matrix` is T sessions x N variants of one strategy (the V2 sweep). Rows are
    cut into `n_blocks` contiguous blocks; for every way of choosing half of them
    as in-sample, the in-sample best variant's out-of-sample rank is taken. PBO
    is the share of splits where that rank is below the median.
    """
    m = np.asarray(matrix, dtype=float)
    m = np.nan_to_num(m, nan=0.0)
    t, n = m.shape
    if n < 2 or n_blocks < 2 or n_blocks % 2:
        return float("nan")
    size = t // n_blocks
    if size < 5:
        return float("nan")
    m = m[t - size * n_blocks:]
    blocks = m.reshape(n_blocks, size, n)
    s1 = blocks.sum(axis=1)               # (S, N)
    s2 = (blocks ** 2).sum(axis=1)
    lambdas = []
    for is_idx in combinations(range(n_blocks), n_blocks // 2):
        mask = np.zeros(n_blocks, dtype=bool)
        mask[list(is_idx)] = True

        def sr(sel: np.ndarray) -> np.ndarray:
            cnt = sel.sum() * size
            mu = s1[sel].sum(axis=0) / cnt
            var = s2[sel].sum(axis=0) / cnt - mu ** 2
            return np.where(var > 0, mu / np.sqrt(np.maximum(var, 1e-18)), 0.0)

        sr_is, sr_oos = sr(mask), sr(~mask)
        best = int(np.argmax(sr_is))
        rank = stats.rankdata(sr_oos)[best]          # 1 = worst .. N = best
        omega = rank / (n + 1.0)
        lambdas.append(math.log(omega / (1.0 - omega)))
    return float(np.mean(np.asarray(lambdas) <= 0.0))


def summary(r, benchmark=None, rf_annual: float = 0.0, turnover=None,
            trades: int | None = None) -> dict[str, float]:
    out = {
        "sharpe": sharpe(r, rf_annual), "sortino": sortino(r, rf_annual),
        "cagr": cagr(r), "volatility": volatility(r), "max_drawdown": max_drawdown(r),
        "calmar": calmar(r), "hit_rate": hit_rate(r), "sessions": int(_clean(r).size),
    }
    if benchmark is not None:
        out["information_ratio"] = information_ratio(r, benchmark)
        out["beta"] = beta(r, benchmark)
        out["benchmark_sharpe"] = sharpe(benchmark, rf_annual)
    if turnover is not None:
        out["annual_turnover"] = float(np.nanmean(np.asarray(turnover, dtype=float)) * PERIODS)
    if trades is not None:
        out["trades"] = int(trades)
    return {k: (round(v, 6) if isinstance(v, float) else v) for k, v in out.items()}
