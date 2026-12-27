"""What a strategy is on this desk: a hypothesis with a mechanism, then a rule.

Every strategy declares, before any result exists:

* the **hypothesis** and the **economic rationale** (charter: research, not
  mining — no strategy without a stated mechanism);
* the **paper** it comes from and the vendored **card** it implements, when
  there is one;
* its **default parameters** (V1) and the **grid** V2 may sweep, fixed in code
  so the sweep cannot widen after a disappointing result;
* the **feature-store columns** it reads, which become knowledge-graph edges:
  change a feature's SQL and the PR report names every strategy it reaches.

A strategy is a pure function of the panel up to each date. `target_weights`
adds the rebalance schedule; the engine adds execution at the next open.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from trading_india.backtest.engine import hold_between_rebalances
from trading_india.science.panel import MarketPanel

WeightFn = Callable[[MarketPanel, dict], pd.DataFrame]


@dataclass(frozen=True)
class StrategySpec:
    strategy_id: str
    family: str
    title: str
    hypothesis: str
    rationale: str
    reference: str
    card_id: str | None
    rebalance: str                       # D, W or M
    params: dict
    param_grid: dict
    features: tuple[str, ...]
    fn: WeightFn = field(repr=False, compare=False)
    requires_fno: bool = False
    revision: int = 1

    def target_weights(self, panel: MarketPanel, params: dict | None = None) -> pd.DataFrame:
        p = {**self.params, **(params or {})}
        w = self.fn(panel, p).reindex(index=panel.dates, columns=panel.symbols)
        w = w.replace([np.inf, -np.inf], np.nan).fillna(0.0)
        return hold_between_rebalances(w, self.rebalance)

    @property
    def spec_hash(self) -> str:
        """Identity of the pre-registered spec; a change means a new revision."""
        blob = repr((self.strategy_id, self.hypothesis, self.rebalance,
                     sorted(self.params.items()), sorted((k, tuple(v)) for k, v
                                                         in self.param_grid.items()),
                     self.features, self.revision))
        return hashlib.sha256(blob.encode()).hexdigest()[:16]


# ---------------------------------------------------------------- helpers ----
def equal_weight(mask: pd.DataFrame) -> pd.DataFrame:
    m = mask.astype(float).fillna(0.0)
    n = m.sum(axis=1).replace(0, np.nan)
    return m.div(n, axis=0).fillna(0.0)


def top_fraction(score: pd.DataFrame, frac: float, highest: bool = True,
                 min_names: int = 3) -> pd.DataFrame:
    """Equal weights on the top (or bottom) `frac` of names by score, per date."""
    pct = score.rank(axis=1, pct=True, ascending=not highest)
    valid = score.notna().sum(axis=1) >= min_names
    mask = (pct <= frac) & score.notna()
    mask = mask.where(valid, False)
    return equal_weight(mask)


def inverse_vol_weights(mask: pd.DataFrame, vol: pd.DataFrame) -> pd.DataFrame:
    """Risk-balanced weights over the whole universe; unselected names stay in cash."""
    iv = (1.0 / vol.replace(0, np.nan))
    denom = iv.sum(axis=1).replace(0, np.nan)
    return (iv.where(mask, 0.0).div(denom, axis=0)).fillna(0.0)


def panel_fingerprint(panel: MarketPanel) -> str:
    c = panel.close
    blob = f"{c.shape}|{c.index[0]}|{c.index[-1]}|{np.nansum(c.to_numpy()):.6f}"
    return hashlib.sha256(blob.encode()).hexdigest()[:16]
