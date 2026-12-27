"""The desk's strategy library: ten published ideas, each with its mechanism.

Card ids point into the vendored awesome-claude-trading library
(`vendor/awesome-claude-trading/strategies/<card_id>.md`). Long-only unless
`requires_fno`: NSE cash equity cannot be shorted overnight, so a long-short
idea is researched here and could only ever trade through F&O.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd

from trading_india.science import labels as lab
from trading_india.science import models as zoo
from trading_india.science.kalman import hedge_ratio
from trading_india.science.panel import MarketPanel
from trading_india.science.regime import causal_regimes
from trading_india.strategies.base import (
    StrategySpec,
    equal_weight,
    inverse_vol_weights,
    panel_fingerprint,
    top_fraction,
)

_CACHE: dict[tuple, object] = {}


def _cached(key: tuple, build):
    if key not in _CACHE:
        if len(_CACHE) > 32:
            _CACHE.clear()
        _CACHE[key] = build()
    return _CACHE[key]


# ------------------------------------------------------------ momentum -----
def _tsmom(p: MarketPanel, a: dict) -> pd.DataFrame:
    signal = p.f(a["lookback"]) > 0
    return inverse_vol_weights(signal, p.f("vol_63"))


def _xsmom(p: MarketPanel, a: dict) -> pd.DataFrame:
    return top_fraction(p.f("mom_12_1"), a["top_frac"])


def _high52(p: MarketPanel, a: dict) -> pd.DataFrame:
    return top_fraction(p.f("dist_52w_high"), a["top_frac"])


def _vol_managed_mom(p: MarketPanel, a: dict) -> pd.DataFrame:
    """Barroso & Santa-Clara: scale momentum by its own trailing realised volatility."""
    base = top_fraction(p.f("mom_12_1"), a["top_frac"])
    # the unscaled portfolio's daily return, using yesterday's weights: causal
    port = (base.shift(1) * p.returns).sum(axis=1)
    realised = port.rolling(126, min_periods=63).std() * np.sqrt(252)
    scale = (a["target_vol"] / realised.shift(1)).clip(upper=1.0).fillna(0.0)
    return base.mul(scale, axis=0)


# ------------------------------------------------------- mean reversion ----
def _st_reversal(p: MarketPanel, a: dict) -> pd.DataFrame:
    return top_fraction(p.f(a["lookback"]), a["bottom_frac"], highest=False)


def _rsi_pullback(p: MarketPanel, a: dict) -> pd.DataFrame:
    """Buy oversold names in an uptrend; hold until RSI recovers (stateful, causal)."""
    rsi, trend = p.f("rsi_14"), p.f("ma_200_gap") > 0
    enter = (rsi < a["entry_rsi"]) & trend
    leave = (rsi > a["exit_rsi"]) | ~trend
    state = pd.DataFrame(np.where(enter, 1.0, np.where(leave, 0.0, np.nan)),
                         index=rsi.index, columns=rsi.columns).ffill().fillna(0.0)
    w = equal_weight(state > 0)
    return w.clip(upper=1.0 / a["max_positions"])


# ------------------------------------------------------------ risk -------
def _low_vol(p: MarketPanel, a: dict) -> pd.DataFrame:
    return top_fraction(p.f("vol_63"), a["frac"], highest=False)


def _regime_trend(p: MarketPanel, a: dict) -> pd.DataFrame:
    """Trend-following only while the benchmark's causal regime model says calm."""
    if p.benchmark is None:
        raise ValueError("regime_trend needs the benchmark series")
    reg = _cached(("regimes", panel_fingerprint(p)), lambda: causal_regimes(p.benchmark))
    stress = reg["stress_probability"].reindex(p.dates)
    risk_on = (stress < a["stress_threshold"]).fillna(False)
    above = p.f(a["trend_feature"]) > 0
    return equal_weight(above).mul(risk_on.astype(float), axis=0)


# ----------------------------------------------------- relative value ------
def _pairs_kalman(p: MarketPanel, a: dict) -> pd.DataFrame:
    """Same-sector pairs, re-formed yearly on trailing correlation; Kalman spread z-score."""
    logp = np.log(p.close)
    w = pd.DataFrame(0.0, index=p.dates, columns=p.symbols)
    by_sector: dict[str, list[str]] = {}
    for s in p.symbols:
        by_sector.setdefault(p.sectors.get(s, "all"), []).append(s)
    candidates = [pr for names in by_sector.values() for pr in combinations(sorted(names), 2)]
    if not candidates:
        return w
    years = sorted(set(p.dates.year))
    for yr in years[1:]:
        form = logp[logp.index.year == yr - 1].diff()
        trade_idx = p.dates[p.dates.year == yr]
        if form.shape[0] < 120 or trade_idx.empty:
            continue
        corr = {pr: form[pr[0]].corr(form[pr[1]]) for pr in candidates}
        chosen = [pr for pr, c in sorted(corr.items(), key=lambda kv: -np.nan_to_num(kv[1]))
                  if c > 0.5][: a["max_pairs"]]
        for y_sym, x_sym in chosen:
            kf = _cached(("kf", y_sym, x_sym, panel_fingerprint(p)),
                         lambda y=y_sym, x=x_sym: hedge_ratio(logp[y], logp[x]))
            z = (kf["spread"] / kf["spread_sd"]).reindex(trade_idx)
            beta = kf["beta"].reindex(trade_idx).clip(0.2, 5.0)
            pos = pd.Series(np.where(z < -a["entry_z"], 1.0,
                                     np.where(z > a["entry_z"], -1.0,
                                              np.where(z.abs() < a["exit_z"], 0.0, np.nan))),
                            index=trade_idx).ffill().fillna(0.0)
            # Freeze the hedge at entry: re-hedging every session to a drifting beta
            # pays costs on both legs daily for no change in the bet.
            entered = pos.ne(pos.shift(fill_value=0.0)) & pos.ne(0.0)
            beta = beta.where(entered).ffill().fillna(beta)
            gross = 1.0 / a["max_pairs"]
            leg_y = gross / (1.0 + beta)
            w.loc[trade_idx, y_sym] += pos * leg_y
            w.loc[trade_idx, x_sym] -= pos * leg_y * beta
    return w


# ----------------------------------------------------------- learned -------
ML_FEATURES = ["ret_5d", "ret_21d", "ret_63d", "mom_12_1", "vol_21", "vol_63",
               "parkinson_vol_21", "rsi_14", "bb_z_20", "ppo_12_26", "dist_52w_high",
               "volume_z_21", "beta_60", "rel_strength_63", "ma_50_gap", "ma_200_gap"]


def ml_forecast(p: MarketPanel, horizon: int = 10, models=("logit", "rf", "hgb")):
    """Walk-forward, purged, out-of-sample ensemble probabilities. Cached per panel."""
    def build():
        X = zoo.design_matrix(p.features, ML_FEATURES)
        y = lab.panel_labels(p.close, p.f("vol_21"), horizon=horizon)
        return zoo.walk_forward_proba(X, y, names=models)
    return _cached(("ml", panel_fingerprint(p), horizon, tuple(models)), build)


def _ml_meta(p: MarketPanel, a: dict) -> pd.DataFrame:
    """Meta-labelling: a trend primary signal, sized by a classifier's confidence."""
    primary = (p.f("ma_200_gap") > 0) & (p.f("mom_12_1") > 0)
    fc = ml_forecast(p)
    if fc.proba.empty:
        return pd.DataFrame(0.0, index=p.dates, columns=p.symbols)
    prob = fc.proba["ensemble"].unstack("instrument_id").reindex(index=p.dates,
                                                                columns=p.symbols)
    take = primary & (prob > a["threshold"])
    score = prob.where(take)
    return top_fraction(score, a["top_frac"], min_names=1)


# ------------------------------------------------------------- registry ----
REGISTRY: dict[str, StrategySpec] = {s.strategy_id: s for s in [
    StrategySpec(
        "tsmom", "momentum", "Time-series momentum",
        "An instrument whose own past-year return is positive keeps rising over the next month.",
        "Slow diffusion of information and herding make returns autocorrelate at 1-12 months.",
        "Moskowitz, Ooi & Pedersen (2012), Time Series Momentum, JFE 104(2).",
        "multi-asset/time-series-momentum", "M",
        {"lookback": "ret_252d"}, {"lookback": ["ret_63d", "ret_126d", "ret_252d"]},
        ("ret_63d", "ret_126d", "ret_252d", "vol_63"), _tsmom),
    StrategySpec(
        "xsmom_12_1", "momentum", "Cross-sectional momentum (12-1)",
        "Past-year winners, skipping the latest month, outperform past-year losers.",
        "Under-reaction to firm news; the skip month avoids the short-term reversal.",
        "Jegadeesh & Titman (1993), Returns to Buying Winners and Selling Losers, JF 48(1).",
        "equities/cross-sectional-momentum", "M",
        {"top_frac": 0.3}, {"top_frac": [0.2, 0.3, 0.4]},
        ("mom_12_1",), _xsmom),
    StrategySpec(
        "high52", "momentum", "52-week-high momentum",
        "Stocks closest to their 52-week high keep drifting up.",
        "Anchoring: traders treat the 52-week high as a ceiling and under-react to good news.",
        "George & Hwang (2004), The 52-Week High and Momentum Investing, JF 59(5).",
        "equities/52-week-high", "M",
        {"top_frac": 0.3}, {"top_frac": [0.2, 0.3, 0.4]},
        ("dist_52w_high",), _high52),
    StrategySpec(
        "vol_managed_mom", "momentum", "Volatility-managed momentum",
        "Scaling momentum down when its own volatility is high removes most momentum crashes.",
        "Momentum's risk is predictable and its crashes cluster in high-volatility states.",
        "Barroso & Santa-Clara (2015), Momentum Has Its Moments, JFE 116(1).",
        "multi-asset/volatility-targeting", "M",
        {"top_frac": 0.3, "target_vol": 0.15}, {"target_vol": [0.10, 0.15, 0.20]},
        ("mom_12_1", "ret_1d"), _vol_managed_mom),
    StrategySpec(
        "st_reversal", "mean_reversion", "Short-term reversal",
        "Last week's biggest losers outperform next week.",
        "Liquidity provision: losers are sold by demanders of immediacy and bounce back.",
        "Jegadeesh (1990), Evidence of Predictable Behavior of Security Returns, JF 45(3); "
        "Lehmann (1990), Fads, Martingales, and Market Efficiency, QJE 105(1).",
        "equities/short-term-reversal", "W",
        {"lookback": "ret_5d", "bottom_frac": 0.2},
        {"lookback": ["ret_5d", "ret_21d"], "bottom_frac": [0.1, 0.2, 0.3]},
        ("ret_5d", "ret_21d"), _st_reversal),
    StrategySpec(
        "rsi_pullback", "mean_reversion", "RSI pullback in an uptrend",
        "Oversold names above their 200-session average recover within days.",
        "Short-term overreaction inside a longer trend; the trend filter avoids falling knives.",
        "Connors & Alvarez (2008), Short Term Trading Strategies That Work (practitioner).",
        None, "D",
        {"entry_rsi": 30, "exit_rsi": 55, "max_positions": 10},
        {"entry_rsi": [25, 30, 35], "exit_rsi": [50, 55, 60]},
        ("rsi_14", "ma_200_gap"), _rsi_pullback),
    StrategySpec(
        "low_vol", "defensive", "Low-volatility anomaly",
        "The least volatile stocks earn higher risk-adjusted returns than the most volatile.",
        "Leverage-constrained investors overpay for high-beta, lottery-like stocks.",
        "Ang, Hodrick, Xing & Zhang (2006), JF 61(1); Frazzini & Pedersen (2014), "
        "Betting Against Beta, JFE 111(1).",
        "equities/low-volatility", "M",
        {"frac": 0.3}, {"frac": [0.2, 0.3, 0.4]},
        ("vol_63",), _low_vol),
    StrategySpec(
        "regime_trend", "regime", "Regime-filtered trend",
        "Trend-following pays in calm regimes and loses in stressed ones; skip the stressed.",
        "Trend signals are noise when volatility spikes; a causal regime model can tell which.",
        "Faber (2007), A Quantitative Approach to Tactical Asset Allocation, J. Wealth Mgmt; "
        "Hamilton (1989), Econometrica 57(2), for regime switching.",
        "multi-asset/trend-filter-asset-allocation", "W",
        {"trend_feature": "ma_200_gap", "stress_threshold": 0.5},
        {"trend_feature": ["ma_50_gap", "ma_200_gap"], "stress_threshold": [0.5, 0.7]},
        ("ma_50_gap", "ma_200_gap"), _regime_trend),
    StrategySpec(
        "pairs_kalman", "relative_value", "Pairs trading with a Kalman hedge",
        "Prices of close substitutes in one sector mean-revert relative to each other.",
        "Common fundamentals tie the pair; temporary divergence is liquidity, not news.",
        "Gatev, Goetzmann & Rouwenhorst (2006), Pairs Trading, RFS 19(3).",
        "equities/pairs-trading", "D",
        {"entry_z": 2.0, "exit_z": 0.5, "max_pairs": 5},
        {"entry_z": [1.5, 2.0, 2.5], "exit_z": [0.0, 0.5]},
        ("ret_1d",), _pairs_kalman, requires_fno=True),
    StrategySpec(
        "ml_meta", "machine_learning", "Meta-labelled trend with a model ensemble",
        "A classifier can tell which trend signals will hit their profit-take first.",
        "Primary signal from a documented anomaly; the model only sizes it (no feature mining).",
        "López de Prado (2018), Advances in Financial Machine Learning, ch. 3 and 7.",
        None, "W",
        {"threshold": 0.55, "top_frac": 0.5},
        {"threshold": [0.50, 0.55, 0.60], "top_frac": [0.5]},
        tuple(ML_FEATURES), _ml_meta),
]}


def get(strategy_id: str) -> StrategySpec:
    try:
        return REGISTRY[strategy_id]
    except KeyError:
        raise KeyError(f"unknown strategy {strategy_id!r}; known: {sorted(REGISTRY)}") from None
