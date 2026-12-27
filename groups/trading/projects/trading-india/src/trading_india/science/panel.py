"""The market panel every strategy and model reads: wide frames, one per field.

Built from the dbt feature store (`marts.fct_feature_store_daily`) and the
benchmark mart (`marts.fct_index_daily`), never from raw tables: features are
defined once, in SQL, with tests and lineage, and Python only consumes them.
`from_frames` builds the same panel from in-memory data for tests.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from trading_india import catalog

#: Feature-store columns the panel exposes, all computed in dbt.
FEATURES = (
    "ret_1d", "ret_5d", "ret_21d", "ret_63d", "ret_126d", "ret_252d", "mom_12_1",
    "vol_21", "vol_63", "parkinson_vol_21", "atr_14_pct", "rsi_14", "bb_z_20",
    "ppo_12_26", "dist_52w_high", "volume_z_21", "beta_60", "rel_strength_63",
    "ma_50_gap", "ma_200_gap", "xs_rank_mom_12_1", "xs_rank_vol_63",
)


@dataclass
class MarketPanel:
    open: pd.DataFrame
    high: pd.DataFrame
    low: pd.DataFrame
    close: pd.DataFrame
    volume: pd.DataFrame
    features: dict[str, pd.DataFrame] = field(default_factory=dict)
    benchmark: pd.Series | None = None          # NIFTY 50 close
    vix: pd.Series | None = None
    sectors: dict[str, str] = field(default_factory=dict)
    data_mode: str = "synthetic"

    @property
    def dates(self) -> pd.DatetimeIndex:
        return pd.DatetimeIndex(self.close.index)

    @property
    def symbols(self) -> list[str]:
        return list(self.close.columns)

    @property
    def returns(self) -> pd.DataFrame:
        return self.close.pct_change()

    def f(self, name: str) -> pd.DataFrame:
        if name not in self.features:
            raise KeyError(f"feature {name!r} not in the panel; it is defined in "
                           "marts/science/fct_feature_store_daily.sql")
        return self.features[name]

    def slice(self, start=None, end=None) -> MarketPanel:
        s = slice(pd.Timestamp(start) if start else None, pd.Timestamp(end) if end else None)
        return MarketPanel(
            open=self.open.loc[s], high=self.high.loc[s], low=self.low.loc[s],
            close=self.close.loc[s], volume=self.volume.loc[s],
            features={k: v.loc[s] for k, v in self.features.items()},
            benchmark=self.benchmark.loc[s] if self.benchmark is not None else None,
            vix=self.vix.loc[s] if self.vix is not None else None,
            sectors=self.sectors, data_mode=self.data_mode)


def _wide(df: pd.DataFrame, col: str) -> pd.DataFrame:
    w = df.pivot(index="trade_date", columns="instrument_id", values=col)
    w.index = pd.DatetimeIndex(w.index)
    return w.sort_index().astype(float)


def from_long(df: pd.DataFrame, index_df: pd.DataFrame | None = None,
              sectors: dict[str, str] | None = None) -> MarketPanel:
    """Long feature-store rows -> panel. Columns follow the dbt mart's names."""
    feats = {c: _wide(df, c) for c in FEATURES if c in df.columns}
    bench = vix = None
    if index_df is not None and not index_df.empty:
        idx = index_df.pivot(index="trade_date", columns="index_code", values="close_level")
        idx.index = pd.DatetimeIndex(idx.index)
        bench = idx.get(catalog.BENCHMARK_INDEX)
        vix = idx.get(catalog.VOL_INDEX)
    mode = str(df["data_mode"].iloc[0]) if "data_mode" in df.columns and len(df) else "unknown"
    close = _wide(df, "adj_close_price")
    ratio = close / _wide(df, "close_price")  # adjust OHLC by the close's factor
    return MarketPanel(
        open=_wide(df, "open_price") * ratio, high=_wide(df, "high_price") * ratio,
        low=_wide(df, "low_price") * ratio, close=close,
        volume=_wide(df, "volume"), features=feats,
        benchmark=bench.reindex(close.index) if bench is not None else None,
        vix=vix.reindex(close.index) if vix is not None else None,
        sectors=sectors or {}, data_mode=mode)


def load(db: Path | None = None) -> MarketPanel:
    """Read the feature store from the project warehouse."""
    import duckdb

    con = duckdb.connect(str(db or catalog.warehouse_path()), read_only=True)
    try:
        fs = con.execute("select * from marts.fct_feature_store_daily").df()
        ix = con.execute("select index_code, trade_date, close_level "
                         "from marts.fct_index_daily").df()
        sec = dict(con.execute("select instrument_id, sector from marts.dim_instruments").fetchall())
    finally:
        con.close()
    return from_long(fs, ix, sec)


def from_frames(bars: pd.DataFrame, index_bars: pd.DataFrame,
                sectors: dict[str, str] | None = None) -> MarketPanel:
    """Panel straight from raw-shaped bars, computing features in pandas.

    Mirrors the dbt feature SQL closely enough for unit tests; the warehouse path
    (`load`) is the source of truth.
    """
    b = bars.rename(columns={"open": "open_price", "high": "high_price", "low": "low_price",
                             "close": "close_price", "adj_close": "adj_close_price"})
    close = _wide(b, "adj_close_price")
    high, low = _wide(b, "high_price"), _wide(b, "low_price")
    vol = _wide(b, "volume")
    r = close.pct_change()
    lr = np.log(close).diff()
    ix = index_bars.pivot(index="trade_date", columns="index_code", values="close")
    ix.index = pd.DatetimeIndex(ix.index)
    bench = ix.get(catalog.BENCHMARK_INDEX).reindex(close.index)
    br = bench.pct_change()
    gain, loss = r.clip(lower=0), (-r).clip(lower=0)
    rs = gain.rolling(14).mean() / loss.rolling(14).mean()
    prev_c = close.shift(1)
    tr = pd.concat([high - low, (high - prev_c).abs(), (low - prev_c).abs()]).groupby(level=0).max()
    ma20, sd20 = close.rolling(20).mean(), close.rolling(20).std()
    f = {
        "ret_1d": r, "ret_5d": close.pct_change(5), "ret_21d": close.pct_change(21),
        "ret_63d": close.pct_change(63), "ret_126d": close.pct_change(126),
        "ret_252d": close.pct_change(252), "mom_12_1": close.shift(21) / close.shift(252) - 1,
        "vol_21": lr.rolling(21).std(), "vol_63": lr.rolling(63).std(),
        "parkinson_vol_21": np.sqrt((np.log(high / low) ** 2).rolling(21).mean() / (4 * np.log(2))),
        "atr_14_pct": tr.rolling(14).mean() / close, "rsi_14": 100 - 100 / (1 + rs),
        "bb_z_20": (close - ma20) / sd20,
        "ppo_12_26": close.rolling(12).mean() / close.rolling(26).mean() - 1,
        "dist_52w_high": close / close.rolling(252).max() - 1,
        "volume_z_21": (vol - vol.rolling(21).mean()) / vol.rolling(21).std(),
        "beta_60": r.rolling(60).cov(br).div(br.rolling(60).var(), axis=0),
        "rel_strength_63": close.pct_change(63).sub(bench.pct_change(63), axis=0),
        "ma_50_gap": close / close.rolling(50).mean() - 1,
        "ma_200_gap": close / close.rolling(200).mean() - 1,
    }
    f["xs_rank_mom_12_1"] = f["mom_12_1"].rank(axis=1, pct=True)
    f["xs_rank_vol_63"] = f["vol_63"].rank(axis=1, pct=True)
    vix = ix.get(catalog.VOL_INDEX)
    return MarketPanel(open=_wide(b, "open_price"), high=high, low=low, close=close, volume=vol,
                       features=f, benchmark=bench,
                       vix=vix.reindex(close.index) if vix is not None else None,
                       sectors=sectors or {}, data_mode="synthetic")
