"""The model zoo, and walk-forward training that cannot see the future.

Learners: L2 logistic regression (the linear baseline every other model has to
beat), random forest, histogram gradient boosting (sklearn's LightGBM-style
learner), and LightGBM / XGBoost when installed (`uv sync --extra ml-extra`).
The ensemble is a soft vote. Every forecast this module emits is out of sample:
a model refit at `train_until` only ever sees samples whose label was known by
then (`t1 <= train_until`), which is purging applied to walk-forward.

Feature importance is permutation importance on held-out data (mean decrease in
accuracy), not impurity importance, which is biased towards high-cardinality
features and measured in-sample.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from trading_india.science.cv import PurgedKFold, expanding_refits

SEED = 11
L2_STRENGTH = 2.0     # ridge penalty on the standardised features


def _logit() -> LogisticRegression:
    """scikit-learn 1.10 renamed the penalty to `alpha` (and deprecated `C = 1/alpha`);
    Python 3.11 caps at 1.9, so both spellings stay supported."""
    if "alpha" in inspect.signature(LogisticRegression).parameters:
        return LogisticRegression(alpha=L2_STRENGTH, max_iter=500)
    return LogisticRegression(C=1.0 / L2_STRENGTH, max_iter=500)


def zoo(names: tuple[str, ...] = ("logit", "rf", "hgb")) -> dict[str, object]:
    models: dict[str, object] = {}
    for n in names:
        if n == "logit":
            models[n] = make_pipeline(StandardScaler(), _logit())
        elif n == "rf":
            models[n] = RandomForestClassifier(n_estimators=200, max_depth=6, min_samples_leaf=50,
                                               max_features="sqrt", n_jobs=-1, random_state=SEED)
        elif n == "hgb":
            models[n] = HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05,
                                                       max_iter=200, l2_regularization=1.0,
                                                       min_samples_leaf=100, random_state=SEED)
        elif n == "lgbm":
            try:
                from lightgbm import LGBMClassifier
            except ImportError:
                continue
            models[n] = LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=15,
                                       min_child_samples=100, subsample=0.8, colsample_bytree=0.8,
                                       random_state=SEED, verbose=-1)
        elif n == "xgb":
            try:
                from xgboost import XGBClassifier
            except ImportError:
                continue
            models[n] = XGBClassifier(n_estimators=300, max_depth=4, learning_rate=0.03,
                                      subsample=0.8, colsample_bytree=0.8, random_state=SEED,
                                      eval_metric="logloss")
        else:
            raise KeyError(f"unknown model {n!r}")
    return models


def design_matrix(features: dict[str, pd.DataFrame], names: list[str]) -> pd.DataFrame:
    """Stack wide features into a (trade_date, instrument_id) x feature frame."""
    cols = {}
    for n in names:
        s = features[n].stack(future_stack=True)
        s.index.names = ["trade_date", "instrument_id"]
        cols[n] = s
    return pd.DataFrame(cols)


@dataclass
class WalkForwardForecast:
    proba: pd.DataFrame                    # index (trade_date, instrument_id), one col per model
    scores: dict[str, dict[str, float]] = field(default_factory=dict)
    importance: dict[str, float] = field(default_factory=dict)


def walk_forward_proba(X: pd.DataFrame, labels: pd.DataFrame, names=("logit", "rf", "hgb"),
                       min_train: int = 504, every: int = 63) -> WalkForwardForecast:
    """Out-of-sample P(win) for every (date, instrument), refit every `every` sessions.

    `labels` has columns trade_date, instrument_id, label, ret, t1. The target is
    the meta-label of AFML 3.6: a long entered that session *wins* when its
    triple-barrier exit return is positive — profit-take, or a vertical barrier
    reached in the money. It sizes a primary signal, so its base rate sits near
    one half; "profit-take touched first" alone would be a ~13% event.
    """
    lab = labels.set_index(["trade_date", "instrument_id"])
    data = X.join(lab[["label", "ret", "t1"]], how="left")
    data["target"] = (data["ret"] > 0).astype(float).where(data["label"].notna())
    dates = pd.DatetimeIndex(X.index.get_level_values("trade_date")).unique().sort_values()
    out = []
    last_fit: dict[str, object] = {}
    last_val: tuple[pd.DataFrame, pd.Series] | None = None
    for train_until, p_from, p_to in expanding_refits(dates, min_train, every):
        d = data.index.get_level_values("trade_date")
        known = (data["t1"] <= train_until) & data["label"].notna()   # purge: label known
        train = data[known & (d <= train_until)].dropna(subset=list(X.columns))
        test = data[(d >= p_from) & (d <= p_to)].dropna(subset=list(X.columns))
        if len(train) < 500 or test.empty:
            continue
        y = train["target"].astype(int)
        if y.nunique() < 2:
            continue
        preds = {}
        for name, model in zoo(tuple(names)).items():
            model.fit(train[X.columns], y)
            preds[name] = model.predict_proba(test[X.columns])[:, 1]
            last_fit[name] = model
        frame = pd.DataFrame(preds, index=test.index)
        frame["ensemble"] = frame.mean(axis=1)
        out.append(frame)
        scored = test.dropna(subset=["target"])
        if not scored.empty:
            last_val = (scored[X.columns], scored["target"].astype(int))
    proba = pd.concat(out).sort_index() if out else pd.DataFrame()
    result = WalkForwardForecast(proba=proba)
    if not proba.empty:
        truth = data.loc[proba.index, "target"]
        ok = truth.notna()
        y_true = truth[ok].astype(int)
        for col in proba.columns:
            p = proba.loc[ok, col].clip(1e-6, 1 - 1e-6)
            if y_true.nunique() < 2:
                continue
            result.scores[col] = {
                "auc": round(float(roc_auc_score(y_true, p)), 4),
                "log_loss": round(float(log_loss(y_true, p)), 4),
                "brier": round(float(brier_score_loss(y_true, p)), 4),
                "accuracy": round(float(accuracy_score(y_true, p > 0.5)), 4),
            }
    if last_val is not None and "hgb" in last_fit and last_val[1].nunique() > 1:
        imp = permutation_importance(last_fit["hgb"], last_val[0], last_val[1], n_repeats=5,
                                     random_state=SEED, scoring="roc_auc")
        result.importance = {c: round(float(v), 5)
                             for c, v in zip(X.columns, imp.importances_mean, strict=True)}
    return result


def purged_cv_score(X: pd.DataFrame, labels: pd.DataFrame, name: str = "hgb",
                    n_splits: int = 5) -> dict[str, float]:
    """Purged k-fold AUC of one learner — the model-selection diagnostic."""
    lab = labels.set_index(["trade_date", "instrument_id"])
    data = X.join(lab[["label", "ret", "t1"]], how="inner").dropna()
    t0 = pd.Series(data.index.get_level_values("trade_date"))
    aucs = []
    for tr, te in PurgedKFold(n_splits).split(t0, data["t1"].reset_index(drop=True)):
        ytr = (data["ret"].iloc[tr] > 0).astype(int)
        yte = (data["ret"].iloc[te] > 0).astype(int)
        if ytr.nunique() < 2 or yte.nunique() < 2:
            continue
        m = zoo((name,))[name]
        m.fit(data[X.columns].iloc[tr], ytr)
        aucs.append(roc_auc_score(yte, m.predict_proba(data[X.columns].iloc[te])[:, 1]))
    return {"auc_mean": float(np.mean(aucs)) if aucs else float("nan"),
            "auc_std": float(np.std(aucs)) if aucs else float("nan"), "folds": len(aucs)}
