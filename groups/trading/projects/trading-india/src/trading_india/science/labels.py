"""Labels for supervised models: triple-barrier (López de Prado, AFML ch. 3).

A fixed-horizon sign label ignores the path: a trade that hit its stop on day 2
and recovered by day 10 is labelled a win. The triple barrier labels by which
barrier is touched first — profit-take, stop-loss (both scaled by the
instrument's own volatility), or the vertical barrier at `horizon` sessions —
and records `t1`, when the label became known. `t1` is what purged
cross-validation needs to stop training on information from the test fold.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def triple_barrier(close: pd.Series, vol: pd.Series, horizon: int = 10,
                   pt_mult: float = 1.5, sl_mult: float = 1.0) -> pd.DataFrame:
    """Per-session label in {-1, 0, 1} with `t1` (index of the exit session)."""
    c = close.to_numpy(dtype=float)
    v = vol.reindex(close.index).to_numpy(dtype=float)
    n = c.size
    labels = np.full(n, np.nan)
    rets = np.full(n, np.nan)
    t1 = np.full(n, -1, dtype=int)
    for i in range(n - 1):
        if not np.isfinite(v[i]) or v[i] <= 0 or not np.isfinite(c[i]):
            continue
        end = min(i + horizon, n - 1)
        width = v[i] * np.sqrt(horizon)
        up, dn = pt_mult * width, -sl_mult * width
        path = c[i + 1:end + 1] / c[i] - 1.0
        if path.size == 0:
            continue
        hit_up = np.flatnonzero(path >= up)
        hit_dn = np.flatnonzero(path <= dn)
        first_up = hit_up[0] if hit_up.size else np.inf
        first_dn = hit_dn[0] if hit_dn.size else np.inf
        if first_up < first_dn:
            k, lab = int(first_up), 1
        elif first_dn < first_up:
            k, lab = int(first_dn), -1
        else:
            k, lab = path.size - 1, 0
        labels[i], rets[i], t1[i] = lab, path[k], i + 1 + k
    idx = close.index
    t1_dates = pd.Series([idx[j] if j >= 0 else pd.NaT for j in t1], index=idx)
    return pd.DataFrame({"label": labels, "ret": rets, "t1": t1_dates}, index=idx)


def panel_labels(close: pd.DataFrame, vol: pd.DataFrame, **kw) -> pd.DataFrame:
    """Stacked (date, instrument) labels for every column of `close`."""
    out = []
    for sym in close.columns:
        lab = triple_barrier(close[sym].dropna(), vol[sym], **kw)
        lab["instrument_id"] = sym
        out.append(lab.reset_index(names="trade_date"))
    return pd.concat(out, ignore_index=True).dropna(subset=["label"])
