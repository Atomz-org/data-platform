"""Cross-validation that respects time: purged k-fold with embargo.

Ordinary k-fold leaks: a training sample whose label window `[t0, t1]` overlaps
the test fold has seen the test fold's prices. Purging drops those samples; the
embargo also drops the samples just after the test fold, whose features are
built from the test fold's returns (AFML ch. 7).
"""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np
import pandas as pd


class PurgedKFold:
    def __init__(self, n_splits: int = 5, embargo_pct: float = 0.01):
        if n_splits < 2:
            raise ValueError("n_splits must be >= 2")
        self.n_splits = n_splits
        self.embargo_pct = embargo_pct

    def split(self, t0: pd.Series, t1: pd.Series) -> Iterator[tuple[np.ndarray, np.ndarray]]:
        """`t0` = when each sample's features are known, `t1` = when its label is."""
        t0 = pd.to_datetime(pd.Series(t0).reset_index(drop=True))
        t1 = pd.to_datetime(pd.Series(t1).reset_index(drop=True)).fillna(t0)
        dates = np.sort(t0.unique())
        embargo = int(len(dates) * self.embargo_pct)
        for fold_dates in np.array_split(dates, self.n_splits):
            if fold_dates.size == 0:
                continue
            lo, hi = fold_dates[0], fold_dates[-1]
            test = t0.between(lo, hi).to_numpy()
            hi_pos = np.searchsorted(dates, hi)
            emb_hi = dates[min(hi_pos + embargo, len(dates) - 1)]
            overlaps = (t0.to_numpy() <= hi) & (t1.to_numpy() >= lo)
            embargoed = (t0.to_numpy() > hi) & (t0.to_numpy() <= emb_hi)
            train = ~test & ~overlaps & ~embargoed
            yield np.flatnonzero(train), np.flatnonzero(test)


def expanding_refits(dates: pd.DatetimeIndex, min_train: int = 504,
                     every: int = 63) -> list[tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp]]:
    """(train_until, predict_from, predict_to) for causal walk-forward refits."""
    d = pd.DatetimeIndex(dates).sort_values().unique()
    out = []
    for k in range(min_train, len(d), every):
        out.append((d[k - 1], d[k], d[min(k + every, len(d)) - 1]))
    return out
