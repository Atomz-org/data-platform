"""Allocating across strategies: Hierarchical Risk Parity and inverse volatility.

HRP (López de Prado, 2016) clusters the return streams by correlation, orders
the covariance matrix so similar streams sit together, then splits capital top
down by inverse cluster variance. It needs no matrix inversion, so it stays
stable where mean-variance optimisation blows up on a near-singular covariance —
which a set of momentum variants always is.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.spatial.distance import squareform


def inverse_vol(returns: pd.DataFrame) -> pd.Series:
    vol = returns.std(ddof=1).replace(0, np.nan)
    w = 1.0 / vol
    return (w / w.sum()).fillna(0.0)


def _cluster_var(cov: pd.DataFrame, items: list[str]) -> float:
    sub = cov.loc[items, items]
    iv = 1.0 / np.diag(sub)
    w = iv / iv.sum()
    return float(w @ sub.to_numpy() @ w)


def hrp(returns: pd.DataFrame) -> pd.Series:
    r = returns.dropna(how="all").fillna(0.0)
    keep = [c for c in r.columns if r[c].std(ddof=1) > 0]
    if len(keep) == 0:
        return pd.Series(dtype=float)
    if len(keep) == 1:
        return pd.Series({keep[0]: 1.0})
    r = r[keep]
    cov, corr = r.cov(), r.corr().clip(-1, 1)
    dist = np.sqrt(np.clip((1 - corr.to_numpy()) / 2.0, 0.0, None))
    np.fill_diagonal(dist, 0.0)
    order = [keep[i] for i in leaves_list(linkage(squareform(dist, checks=False), "single"))]
    w = pd.Series(1.0, index=order)
    clusters = [order]
    while clusters:
        nxt = []
        for c in clusters:
            if len(c) < 2:
                continue
            half = len(c) // 2
            left, right = c[:half], c[half:]
            vl, vr = _cluster_var(cov, left), _cluster_var(cov, right)
            a = 1.0 - vl / (vl + vr)
            w[left] *= a
            w[right] *= 1.0 - a
            nxt += [left, right]
        clusters = nxt
    return (w / w.sum()).reindex(returns.columns).fillna(0.0)


def vol_target(weights: pd.DataFrame, port_returns_est: pd.Series, target_annual: float = 0.12,
               max_leverage: float = 1.0) -> pd.DataFrame:
    """Scale a weight panel so ex-ante volatility tracks `target_annual` (causal input)."""
    scale = (target_annual / np.sqrt(252) / port_returns_est).clip(upper=max_leverage)
    return weights.mul(scale.fillna(0.0), axis=0)
