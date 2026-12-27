"""Market regimes the strategies can condition on — without looking ahead.

A Gaussian mixture on (21-session return, 21-session volatility) of the
benchmark, with components ordered by volatility so component 0 is always the
calm regime. Fitting it once on the whole sample and labelling every day would
leak: the mixture would know the 2020 crash when labelling 2019. So it is refit
on an expanding window and each block is labelled by the model fitted before it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.mixture import GaussianMixture

from trading_india.science.cv import expanding_refits

LABELS = {2: ("calm", "stressed"), 3: ("calm", "normal", "stressed")}


def regime_features(benchmark: pd.Series) -> pd.DataFrame:
    r = np.log(benchmark).diff()
    return pd.DataFrame({"ret_21": r.rolling(21).sum(),
                         "vol_21": r.rolling(21).std() * np.sqrt(252)}).dropna()


def causal_regimes(benchmark: pd.Series, n_states: int = 2, min_train: int = 504,
                   every: int = 63, seed: int = 3) -> pd.DataFrame:
    """Per session: regime label and P(highest-volatility state)."""
    feats = regime_features(benchmark)
    rows = []
    for train_until, p_from, p_to in expanding_refits(feats.index, min_train, every):
        train = feats.loc[:train_until]
        gm = GaussianMixture(n_components=n_states, covariance_type="full", random_state=seed,
                             n_init=3).fit(train.to_numpy())
        order = np.argsort(gm.means_[:, 1])            # by mean volatility
        block = feats.loc[p_from:p_to]
        if block.empty:
            continue
        proba = gm.predict_proba(block.to_numpy())[:, order]
        state = proba.argmax(axis=1)
        rows.append(pd.DataFrame({
            "regime_label": [LABELS[n_states][s] for s in state],
            "stress_probability": proba[:, -1],
        }, index=block.index))
    return pd.concat(rows) if rows else pd.DataFrame(columns=["regime_label", "stress_probability"])
