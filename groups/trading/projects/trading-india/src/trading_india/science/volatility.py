"""Volatility models: EWMA (RiskMetrics) and GARCH(1,1) by maximum likelihood.

GARCH(1,1):  s2[t] = omega + alpha * r[t-1]^2 + beta * s2[t-1],
with omega > 0, alpha, beta >= 0, alpha + beta < 1. Fitted by Gaussian
quasi-maximum likelihood on demeaned returns. `causal_garch_forecast` refits on
an expanding window and filters forward with frozen parameters, so the forecast
for session t uses returns up to t-1 only.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.signal import lfilter


def _variance_path(omega: float, alpha: float, beta: float, e: np.ndarray,
                   s2_0: float) -> np.ndarray:
    """s2[0] = s2_0; s2[t] = omega + alpha*e[t-1]^2 + beta*s2[t-1], as one linear filter."""
    s2 = np.empty(e.size)
    s2[0] = s2_0
    if e.size > 1:
        u = omega + alpha * e[:-1] ** 2
        s2[1:], _ = lfilter([1.0], [1.0, -beta], u, zi=[beta * s2_0])
    return s2


def ewma_vol(r: pd.Series | pd.DataFrame, lam: float = 0.94) -> pd.Series | pd.DataFrame:
    """One-step-ahead EWMA volatility (per period), lagged so it is causal."""
    return np.sqrt((r ** 2).ewm(alpha=1 - lam, adjust=False).mean()).shift(1)


@dataclass(frozen=True)
class Garch11:
    omega: float
    alpha: float
    beta: float
    mu: float

    @property
    def persistence(self) -> float:
        return self.alpha + self.beta

    @property
    def long_run_vol(self) -> float:
        return float(np.sqrt(self.omega / max(1e-12, 1 - self.persistence)))

    def filter(self, r: np.ndarray, s2_0: float | None = None) -> np.ndarray:
        """Conditional variance s2[t] for each t, from returns up to t-1."""
        e = np.asarray(r, dtype=float) - self.mu
        return _variance_path(self.omega, self.alpha, self.beta, e,
                              s2_0 if s2_0 is not None else float(np.var(e)))


def _nll(theta: np.ndarray, e: np.ndarray) -> float:
    omega, alpha, beta = theta
    if omega <= 0 or alpha < 0 or beta < 0 or alpha + beta >= 0.9999:
        return 1e12
    s2 = _variance_path(omega, alpha, beta, e, float(e.var()))
    if np.any(s2 <= 0):
        return 1e12
    return float(0.5 * np.sum(np.log(2 * np.pi * s2) + e ** 2 / s2))


def fit_garch(r: pd.Series | np.ndarray) -> Garch11:
    a = np.asarray(r, dtype=float)
    a = a[np.isfinite(a)]
    mu = float(a.mean())
    e = a - mu
    var = float(e.var())
    x0 = np.array([var * 0.05, 0.08, 0.90])
    res = minimize(_nll, x0, args=(e,), method="Nelder-Mead",
                   options={"maxiter": 2000, "xatol": 1e-10, "fatol": 1e-8})
    omega, alpha, beta = res.x
    return Garch11(float(omega), float(alpha), float(beta), mu)


def causal_garch_forecast(r: pd.Series, min_train: int = 504, refit_every: int = 126) -> pd.Series:
    """Per-period volatility forecast for each session, causal by construction."""
    a = r.fillna(0.0).to_numpy(dtype=float)
    out = np.full(a.size, np.nan)
    model = None
    s2_prev = None
    for t in range(min_train, a.size):
        if model is None or (t - min_train) % refit_every == 0:
            model = fit_garch(a[:t])
            s2_prev = model.filter(a[:t])[-1]
        e_prev = a[t - 1] - model.mu
        s2_t = model.omega + model.alpha * e_prev ** 2 + model.beta * s2_prev
        out[t] = np.sqrt(s2_t)
        s2_prev = s2_t
    return pd.Series(out, index=r.index, name="garch_vol_forecast")
