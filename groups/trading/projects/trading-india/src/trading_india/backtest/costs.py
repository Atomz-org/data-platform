"""NSE cash-equity costs: every rupee a round trip actually costs.

Rates live in `config/costs_nse_equity.yaml`, never in code (ADR-0004). A
backtest that does not pay these is not a result: on NSE delivery the
statutory charges alone are ~0.22% a round trip, which is the whole edge of
most short-horizon ideas.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from trading_india import catalog

COSTS_FILE = catalog.CONFIG_DIR / "costs_nse_equity.yaml"


@dataclass(frozen=True)
class CostModel:
    buy_rate: float           # fraction of value bought
    sell_rate: float          # fraction of value sold
    slippage: float           # fraction per side
    dp_charge_inr: float      # flat, per scrip per sell day
    capital_inr: float
    as_of: str
    product: str = "delivery"

    @property
    def round_trip(self) -> float:
        return self.buy_rate + self.sell_rate + 2 * self.slippage

    def scaled(self, factor: float) -> CostModel:
        """Every proportional cost times `factor` — the V3 cost stress."""
        return CostModel(self.buy_rate * factor, self.sell_rate * factor,
                         self.slippage * factor, self.dp_charge_inr * factor,
                         self.capital_inr, self.as_of, self.product)


def _side_rates(p: dict) -> tuple[float, float]:
    # Brokerage as a rate; the per-order cap only binds for small orders on
    # intraday, and the daily strategies trade delivery where brokerage is zero.
    gst_base = p["brokerage"] + p["exchange_txn"] + p["sebi_fee"]
    gst = p["gst"] * gst_base
    buy = gst_base + gst + p["stt_buy"] + p["stamp_duty_buy"]
    sell = gst_base + gst + p["stt_sell"]
    return buy, sell


def load(product: str = "delivery", path: Path = COSTS_FILE) -> CostModel:
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    p = cfg[product]
    buy, sell = _side_rates(p)
    return CostModel(buy_rate=buy, sell_rate=sell,
                     slippage=cfg["slippage_bps_per_side"] / 1e4,
                     dp_charge_inr=float(p.get("dp_charge_inr_per_sell", 0.0)),
                     capital_inr=float(cfg["capital_inr"]), as_of=str(cfg["as_of"]),
                     product=product)


def zero() -> CostModel:
    return CostModel(0.0, 0.0, 0.0, 0.0, 1.0, "none", "frictionless")
