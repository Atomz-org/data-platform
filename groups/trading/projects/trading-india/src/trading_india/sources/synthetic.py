"""A deterministic synthetic NSE, for CI, tests and offline development.

Not a forecast and not real data: every row it produces carries
`data_mode = 'synthetic'`, and the semantic layer exposes that column as a
dimension, so no number computed from it can be mistaken for a market fact.

What it models, and why each piece exists:

* **Sessions**: weekdays from 2016-01-01, minus the three fixed-date national
  holidays NSE always closes for (26 Jan, 15 Aug, 2 Oct). Movable holidays are
  not simulated; live data carries the real calendar.
* **Market factor** with two volatility regimes (a Markov chain), so regime
  models and volatility targeting have something real to find.
* **Sector factors** and **idiosyncratic noise**, so cross-sectional strategies
  see correlated groups the way they do on NSE.
* **A slowly-moving latent drift** per stock (AR(1)), which plants weak
  time-series and cross-sectional momentum, and **a small negative lag-1
  idiosyncratic autocorrelation**, which plants short-term reversal. Both are
  deliberately small: costs should kill the fast version and not the slow one,
  which is the textbook outcome and what the research loop must rediscover.
* **OHLC** consistent with the close path (opening gaps carry ~30% of the day's
  move; ranges scale with volatility), and log-normal volume coupled to |return|.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

SEED = 20161
START = date(2016, 1, 1)
FIXED_HOLIDAYS = {(1, 26), (8, 15), (10, 2)}


def sessions(start: date = START, end: date | None = None) -> pd.DatetimeIndex:
    end = end or date(2026, 12, 24)
    days = pd.bdate_range(start, end)
    keep = [d for d in days if (d.month, d.day) not in FIXED_HOLIDAYS]
    return pd.DatetimeIndex(keep, name="trade_date")


@dataclass
class SyntheticMarket:
    dates: pd.DatetimeIndex
    bars: pd.DataFrame        # long: instrument_id, trade_date, OHLCV
    index_bars: pd.DataFrame  # long: index_code, trade_date, OHLC


def simulate(instruments: list[tuple[str, str]], start: date = START, end: date | None = None,
             seed: int = SEED) -> SyntheticMarket:
    """`instruments` is [(instrument_id, sector)]. Same inputs, same output, always."""
    rng = np.random.default_rng(seed)
    dates = sessions(start, end)
    n_days, n_ins = len(dates), len(instruments)

    # -- market regimes: 0 calm, 1 stressed -------------------------------------
    p_stay = np.array([0.99, 0.95])
    regime = np.zeros(n_days, dtype=int)
    for t in range(1, n_days):
        prev = regime[t - 1]
        regime[t] = prev if rng.random() < p_stay[prev] else 1 - prev
    mkt_vol = np.where(regime == 0, 0.0085, 0.0190)
    mkt_mu = np.where(regime == 0, 0.00050, -0.00060)
    mkt = mkt_mu + mkt_vol * rng.standard_normal(n_days)

    sectors = sorted({s for _, s in instruments})
    sec_ret = {s: 0.006 * rng.standard_normal(n_days) for s in sectors}

    beta = rng.uniform(0.6, 1.4, n_ins)
    idio_vol = rng.uniform(0.009, 0.020, n_ins)
    start_px = np.exp(rng.uniform(np.log(150), np.log(4000), n_ins))

    # Latent drift: weak, persistent -> momentum. Lag-1 idio reversal -> reversal.
    alpha = np.zeros((n_days, n_ins))
    eps_alpha = 0.00012 * rng.standard_normal((n_days, n_ins))
    for t in range(1, n_days):
        alpha[t] = 0.996 * alpha[t - 1] + eps_alpha[t]

    idio = idio_vol * rng.standard_normal((n_days, n_ins))
    idio[1:] += -0.06 * idio[:-1]

    ret = np.empty((n_days, n_ins))
    for j, (_, sector) in enumerate(instruments):
        ret[:, j] = alpha[:, j] + beta[j] * mkt + 0.8 * sec_ret[sector] + idio[:, j]
    ret = np.clip(ret, -0.19, 0.19)  # NSE circuit-like bound on a synthetic day

    close = start_px * np.exp(np.cumsum(np.log1p(ret), axis=0))
    prev_close = np.vstack([start_px, close[:-1]])
    gap_share = 0.3
    open_ = prev_close * np.exp(gap_share * np.log1p(ret) + 0.002 * rng.standard_normal(ret.shape))
    day_vol = np.sqrt((beta * mkt_vol[:, None]) ** 2 + idio_vol ** 2)
    hi_ext = np.abs(rng.standard_normal(ret.shape)) * 0.5 * day_vol
    lo_ext = np.abs(rng.standard_normal(ret.shape)) * 0.5 * day_vol
    high = np.maximum(open_, close) * np.exp(hi_ext)
    low = np.minimum(open_, close) * np.exp(-lo_ext)
    base_vol = np.exp(rng.uniform(np.log(5e5), np.log(2e7), n_ins))
    volume = np.round(base_vol * np.exp(0.35 * rng.standard_normal(ret.shape)
                                        + 25 * np.abs(ret))).astype(np.int64)

    frames = []
    for j, (ins, _) in enumerate(instruments):
        frames.append(pd.DataFrame({
            "instrument_id": ins,
            "trade_date": dates.date,
            "open": np.round(open_[:, j], 2),
            "high": np.round(high[:, j], 2),
            "low": np.round(low[:, j], 2),
            "close": np.round(close[:, j], 2),
            "adj_close": np.round(close[:, j], 2),
            "volume": volume[:, j],
        }))
    bars = pd.concat(frames, ignore_index=True)

    # -- indices -----------------------------------------------------------------
    nifty_ret = mkt
    nifty_close = 7600 * np.exp(np.cumsum(np.log1p(nifty_ret)))
    fin = sec_ret.get("Financials", np.zeros(n_days))
    bank_ret = 1.15 * mkt + 0.9 * fin
    bank_close = 17500 * np.exp(np.cumsum(np.log1p(bank_ret)))
    vix = np.clip(mkt_vol * np.sqrt(252) * 100 * np.exp(0.08 * rng.standard_normal(n_days)), 9, 60)

    def ohlc(code: str, closes: np.ndarray, vol: np.ndarray) -> pd.DataFrame:
        prev = np.concatenate([[closes[0]], closes[:-1]])
        o = prev * np.exp(0.3 * np.log(closes / prev))
        h = np.maximum(o, closes) * np.exp(np.abs(rng.standard_normal(n_days)) * 0.4 * vol)
        lo = np.minimum(o, closes) * np.exp(-np.abs(rng.standard_normal(n_days)) * 0.4 * vol)
        return pd.DataFrame({"index_code": code, "trade_date": dates.date,
                             "open": np.round(o, 2), "high": np.round(h, 2),
                             "low": np.round(lo, 2), "close": np.round(closes, 2)})

    index_bars = pd.concat([
        ohlc("NIFTY50", nifty_close, mkt_vol),
        ohlc("NIFTYBANK", bank_close, mkt_vol * 1.2),
        ohlc("INDIAVIX", vix, np.full(n_days, 0.04)),
    ], ignore_index=True)
    return SyntheticMarket(dates=dates, bars=bars, index_bars=index_bars)
