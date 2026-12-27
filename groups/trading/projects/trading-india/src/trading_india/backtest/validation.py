"""The validation toolkit the research loop's stages are built from.

Data windows follow the vendored ath-quant-desk charter: the first 80% of
history is development, the most recent 20% is the **sealed hold-out**, run once
per strategy revision and never tuned against (`research/holdout.yaml` records
the boundary; the gate refuses any edit to it).
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from trading_india.backtest import metrics


@dataclass(frozen=True)
class Windows:
    dev_start: date
    dev_end: date
    holdout_start: date
    holdout_end: date


def split_windows(index: pd.DatetimeIndex, holdout_frac: float = 0.2,
                  holdout_start: date | None = None) -> Windows:
    idx = pd.DatetimeIndex(index).sort_values()
    if holdout_start is None:
        holdout_start = idx[int(len(idx) * (1 - holdout_frac))].date()
    hs = pd.Timestamp(holdout_start)
    dev = idx[idx < hs]
    hold = idx[idx >= hs]
    return Windows(dev[0].date(), dev[-1].date(), hold[0].date(), hold[-1].date())


def window(r: pd.Series, start: date, end: date) -> pd.Series:
    return r.loc[pd.Timestamp(start):pd.Timestamp(end)]


# ------------------------------------------------------------- V2 sweep ----
def grid(param_grid: dict[str, list]) -> list[dict]:
    keys = sorted(param_grid)
    return [dict(zip(keys, vals, strict=True))
            for vals in itertools.product(*(param_grid[k] for k in keys))]


def params_key(p: dict) -> str:
    return ",".join(f"{k}={p[k]}" for k in sorted(p))


def neighbours(best: dict, param_grid: dict[str, list]) -> list[dict]:
    """Every grid point one step away from `best` in exactly one parameter."""
    out = []
    for k, values in param_grid.items():
        if best[k] not in values:
            continue
        i = values.index(best[k])
        for j in (i - 1, i + 1):
            if 0 <= j < len(values):
                out.append({**best, k: values[j]})
    return out


def neighbourhood_stability(scores: dict[str, float], best: dict,
                            param_grid: dict[str, list]) -> tuple[float, bool]:
    """(median neighbour score / best score, cliff?) — a cliff is a neighbour < 0."""
    b = scores[params_key(best)]
    ns = [scores[params_key(n)] for n in neighbours(best, param_grid) if params_key(n) in scores]
    if not ns or b <= 0:
        return (1.0 if not ns else 0.0), bool(ns and min(ns) < 0)
    return float(np.median(ns) / b), bool(min(ns) < 0)


# ------------------------------------------------------- V3 robustness -----
def stationary_bootstrap(r: pd.Series, n_samples: int = 300, mean_block: int = 10,
                         seed: int = 7) -> np.ndarray:
    """Politis–Romano stationary bootstrap; returns (n_samples, T) resampled paths."""
    a = np.asarray(r, dtype=float)
    t = a.size
    rng = np.random.default_rng(seed)
    new_block = rng.random((n_samples, t)) < 1.0 / mean_block
    new_block[:, 0] = True
    block_id = np.cumsum(new_block, axis=1) - 1
    starts = rng.integers(0, t, size=(n_samples, t))
    first_pos = np.zeros_like(block_id)
    pos = np.broadcast_to(np.arange(t), (n_samples, t))
    first_pos = np.where(new_block, pos, 0)
    first_pos = np.maximum.accumulate(first_pos, axis=1)
    start_of_block = np.take_along_axis(starts, first_pos, axis=1)
    idx = (start_of_block + (pos - first_pos)) % t
    return a[idx]


def bootstrap_sharpe_quantile(r: pd.Series, q: float = 0.05, **kw) -> float:
    paths = stationary_bootstrap(r, **kw)
    sd = paths.std(axis=1, ddof=1)
    srs = np.where(sd > 0, paths.mean(axis=1) / np.where(sd > 0, sd, 1) * np.sqrt(metrics.PERIODS), 0)
    return float(np.quantile(srs, q))


def block_consistency(r: pd.Series, n_blocks: int = 4) -> float:
    """Share of contiguous blocks of the window with a positive Sharpe."""
    parts = np.array_split(np.asarray(r, dtype=float), n_blocks)
    return float(np.mean([metrics.sharpe(p) > 0 for p in parts if p.size > 5]))


# ------------------------------------------------------- V4 walk-forward ---
def walk_forward(returns_by_params: dict[str, pd.Series], n_folds: int = 5,
                 train_frac: float = 0.6) -> dict:
    """Rolling re-selection: pick the best variant on each train stretch, trade the next.

    Valid on full-window return series because every strategy is causal: the
    returns of a variant over a test stretch do not depend on what came after.
    """
    any_r = next(iter(returns_by_params.values()))
    idx = any_r.index
    t = len(idx)
    test_len = int(t * (1 - train_frac) / n_folds)
    train_len = int(t * train_frac)
    oos, is_scores, picks = [], [], []
    for k in range(n_folds):
        a, b = k * test_len, k * test_len + train_len
        c = min(b + test_len, t)
        if c <= b:
            break
        scores = {p: metrics.sharpe(r.iloc[a:b]) for p, r in returns_by_params.items()}
        best = max(scores, key=scores.get)
        picks.append(best)
        is_scores.append(scores[best])
        oos.append(returns_by_params[best].iloc[b:c])
    oos_r = pd.concat(oos) if oos else pd.Series(dtype=float)
    oos_sr = metrics.sharpe(oos_r)
    mean_is = float(np.mean(is_scores)) if is_scores else 0.0
    return {"oos_sharpe": oos_sr, "mean_is_sharpe": mean_is,
            "efficiency": oos_sr / mean_is if mean_is > 0 else 0.0,
            "picks": picks, "oos_returns": oos_r}
