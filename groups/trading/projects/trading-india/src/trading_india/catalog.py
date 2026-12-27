"""Where things are, and what the desk trades.

The universe is the `instruments` seed (`transform/seeds/instruments.csv`): one
file read by dbt as reference data and by Python here, so the two can never
disagree about which symbols exist.

The universe is a *current* large-cap list. A backtest over it on live data
carries survivorship bias (ADR-0003); point-in-time index membership is a
recorded platform gap, never silently assumed.
"""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from functools import cache
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = PROJECT_DIR.parents[3]  # groups/<group>/projects/<project>
TRANSFORM_DIR = PROJECT_DIR / "transform"
SEEDS_DIR = TRANSFORM_DIR / "seeds"
CONFIG_DIR = PROJECT_DIR / "config"
DATA_DIR = PROJECT_DIR / "data"
VENDOR_DIR = Path(os.environ.get("TST_VENDOR_DIR") or REPO_ROOT / "vendor")
"""Pinned upstreams. `TST_VENDOR_DIR` points elsewhere (data-platform keeps its own
`vendor/`; a laptop may keep clones outside the repo)."""

GROUP = "trading"
PROJECT = "trading-india"


def warehouse_path() -> Path:
    """The project's DuckDB file. `PF_DUCKDB_PATH` is data-platform's variable name."""
    env = os.environ.get("PF_DUCKDB_PATH")
    return Path(env) if env else DATA_DIR / "trading_india.duckdb"


def research_dir() -> Path:
    """Research outputs for the current data mode: `research/<mode>/`.

    One ledger and one sealed hold-out per data mode, so synthetic trials never
    count against real-data strategies and a boundary sealed on synthetic dates
    never carries over. `TST_RESEARCH_DIR` overrides it (tests use a temp dir).
    """
    env = os.environ.get("TST_RESEARCH_DIR")
    return Path(env) if env else PROJECT_DIR / "research" / data_mode()


def data_mode() -> str:
    """`synthetic` (default, offline, deterministic) or `yahoo` (free public data)."""
    return os.environ.get("TST_DATA_MODE", "synthetic").strip().lower()


@dataclass(frozen=True)
class Instrument:
    instrument_id: str
    yahoo_symbol: str
    instrument_name: str
    sector: str
    exchange_code: str
    currency_code: str


@dataclass(frozen=True)
class MarketIndex:
    index_code: str
    yahoo_symbol: str
    index_name: str
    exchange_code: str
    is_volatility_index: bool


def _rows(name: str) -> list[dict[str, str]]:
    with (SEEDS_DIR / f"{name}.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


@cache
def instruments() -> tuple[Instrument, ...]:
    return tuple(Instrument(**r) for r in _rows("instruments"))


@cache
def indices() -> tuple[MarketIndex, ...]:
    return tuple(
        MarketIndex(**{**r, "is_volatility_index": r["is_volatility_index"] == "true"})
        for r in _rows("market_indices")
    )


def universe(limit: int | None = None) -> tuple[Instrument, ...]:
    """The traded universe; `TST_UNIVERSE_LIMIT` trims it for fast tests."""
    env = os.environ.get("TST_UNIVERSE_LIMIT")
    n = limit if limit is not None else (int(env) if env else None)
    items = instruments()
    return items[:n] if n else items


BENCHMARK_INDEX = "NIFTY50"
VOL_INDEX = "INDIAVIX"
