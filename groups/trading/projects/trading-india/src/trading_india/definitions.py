"""Dagster entry point — only inside an Atomz-org/data-platform checkout.

The platform factory assembles assets from the dlt sources, the dbt project and the
schedules in groups/trading/loops.yaml. Outside the platform there is no `pf`, and the
pipeline runs through `tst run` (src/trading_india/pipeline.py) instead.
"""

from pathlib import Path

from pf.runtime.dagster_runtime import build_definitions  # type: ignore[import-not-found]

PROJECT_DIR = Path(__file__).resolve().parents[2]

defs = build_definitions(
    group="trading",
    project="trading-india",
    project_dir=PROJECT_DIR,
    source_modules=["trading_india.sources.market_data",
                    "trading_india.sources.strategy_library",
                    "trading_india.sources.research_ledger"],
)
