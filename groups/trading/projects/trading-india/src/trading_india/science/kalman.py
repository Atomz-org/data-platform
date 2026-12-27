"""A Kalman filter for a time-varying hedge ratio (pairs trading).

State: [beta, alpha] in  y[t] = beta[t] * x[t] + alpha[t] + noise, each a random
walk. The filter's one-step prediction error is the tradable spread, and its
predicted variance normalises it — the formulation in E. Chan, *Algorithmic
Trading* (2013), ch. 3. Everything at t uses observations up to t only.

Calibration is for *log* prices (~7-8 for NSE large caps): the state noise
enters the forecast variance as delta * (x^2 + 1), so Chan's delta=1e-4 (set for
raw prices near 60) would swamp the innovation and |z| would never reach an
entry band. delta=1e-6 / obs_var=1e-4 keep the hedge ratio slow-moving, so the
innovation behaves like a mean-reverting residual rather than white noise.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def hedge_ratio(y: pd.Series, x: pd.Series, delta: float = 1e-6,
                obs_var: float = 1e-4) -> pd.DataFrame:
    df = pd.concat([y.rename("y"), x.rename("x")], axis=1).dropna()
    n = len(df)
    wv = delta / (1 - delta) * np.eye(2)
    theta = np.zeros(2)
    p = np.zeros((2, 2))
    out = np.full((n, 4), np.nan)  # beta, alpha, spread (forecast error), spread_sd
    for t, (yt, xt) in enumerate(df[["y", "x"]].to_numpy()):
        h = np.array([xt, 1.0])
        r = p + wv                       # predict
        yhat = h @ theta
        q = h @ r @ h + obs_var
        e = yt - yhat
        k = r @ h / q                    # update
        theta = theta + k * e
        p = r - np.outer(k, h) @ r
        out[t] = (theta[0], theta[1], e, np.sqrt(q))
    return pd.DataFrame(out, index=df.index, columns=["beta", "alpha", "spread", "spread_sd"])
