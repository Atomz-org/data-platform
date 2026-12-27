"""End to end, in order: land, model, learn, validate, land again, model again, graph.

    uv run tst run                                     # every stage
    uv run tst run --stages ingest transform
    TST_DATA_MODE=yahoo uv run tst run                 # real NSE history

| stage | engine | reads | writes |
|---|---|---|---|
| ingest | dlt | Yahoo / synthetic, vendored cards, registry, Kite and Live-NSE-BSE snapshots | `market_data.*`, `strategy_library.*`, `kite.*`, `nse_bse.*` |
| transform | dbt | raw + seeds | staging, intermediate, core + science marts, semantic layer |
| science | Python | `marts.fct_feature_store_daily` | regimes, GARCH, model forecasts (parquet) |
| loop | Python | the panel, the ledger | ledger, cards, STATE.md, signals, portfolio |
| land | dlt | ledger + parquet | `research_ledger.*` |
| research | dbt | `research_ledger.*` | strategy marts + research semantic models |
| graph | tst | dbt manifest, ontology, annotations, registry, ledger | `kg/graph.json`, context card, OKF |

Inside data-platform, Dagster runs the same assets (`definitions.py`); this
module is the standalone runner.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterable
from pathlib import Path

from trading_india import catalog
from trading_india._compat import export_annotations

log = logging.getLogger("trading_india.pipeline")

STAGES = ("ingest", "transform", "science", "loop", "land", "research", "graph")
CONTRACT = catalog.PROJECT_DIR / "contracts" / "annotations.yaml"


def export_contract(path: Path = CONTRACT) -> Path:
    """Write `contracts/annotations.yaml` with every resource of every source module.

    The registry holds only what this process imported, so a stage that lands one
    source must not export what it alone registered: that dropped every other source's
    concepts from the contract, and the graph built from it lost its dlt lineage.
    """
    import importlib

    from trading_india.sources import SOURCE_MODULES

    for name in SOURCE_MODULES:
        importlib.import_module(name)
    return export_annotations(path)


def _env() -> None:
    os.environ.setdefault("PF_DUCKDB_PATH", str(catalog.warehouse_path()))
    os.environ.setdefault("DBT_PROFILES_DIR", str(catalog.TRANSFORM_DIR))
    catalog.DATA_DIR.mkdir(parents=True, exist_ok=True)


def _dlt(source_name: str, source) -> None:
    import dlt

    pipe = dlt.pipeline(pipeline_name=f"trading_india_{source_name}",
                        destination=dlt.destinations.duckdb(str(catalog.warehouse_path())),
                        dataset_name=source_name,
                        pipelines_dir=str(catalog.DATA_DIR / "dlt_pipelines"))
    info = pipe.run(source)
    log.info("dlt %s: %s", source_name, info.asdict().get("loads_ids"))


def ingest() -> None:
    from trading_india.sources import kite, market_data, nse_bse, strategy_library

    _dlt("market_data", market_data.market_data_source())
    _dlt("strategy_library", strategy_library.strategy_library_source())
    if kite.snapshot_dirs():          # Kite MCP snapshots saved by an agent (ADR-0010)
        _dlt("kite", kite.kite_source())
    if nse_bse.snapshot_dirs():       # Live-NSE-BSE MCP snapshots saved by an agent (ADR-0011)
        _dlt("nse_bse", nse_bse.nse_bse_source())
    export_contract()


def portfolio_land() -> None:
    """Land Kite (data/kite/<date>/) and Live-NSE-BSE (data/nse_bse/<date>/) snapshots and
    build only the portfolio and live-market models."""
    from trading_india.sources import kite, nse_bse

    _env()
    _dlt("kite", kite.kite_source())
    if nse_bse.snapshot_dirs():
        _dlt("nse_bse", nse_bse.nse_bse_source())
    export_contract()
    dbt("seed", "--select", "fundamental_metric_map", "industry_sector_map")
    dbt("build", "--select", "tag:portfolio", "tag:live_market")


def dbt(*args: str) -> None:
    from dbt.cli.main import dbtRunner

    cli = [*args, "--project-dir", str(catalog.TRANSFORM_DIR),
           "--profiles-dir", str(catalog.TRANSFORM_DIR)]
    res = dbtRunner().invoke(cli)
    if not res.success:
        raise RuntimeError(f"dbt {' '.join(args)} failed: {res.exception or 'see log above'}")


def transform() -> None:
    dbt("seed")
    dbt("build", "--exclude", "tag:research", "resource_type:seed")


def science(with_ml: bool = True) -> None:
    from trading_india.loop.cycle import science_outputs
    from trading_india.science import panel

    written = science_outputs(panel.load(), with_ml=with_ml)
    log.info("science outputs: %s", written)


def loop(budget: int = 3, with_ml: bool = True) -> None:
    from trading_india.loop.cycle import run_cycle

    rep = run_cycle(budget=budget, with_ml=with_ml)
    log.info("cycle: proposed=%s outcomes=%s", rep.proposed, rep.outcomes)


def land() -> None:
    from trading_india.sources import research_ledger

    _dlt("research_ledger", research_ledger.research_ledger_source())


def research() -> None:
    dbt("build", "--select", "tag:research")


def graph() -> None:
    """Rebuild the knowledge graph.

    Inside data-platform, `pf kg build` owns graph.json (platform layers: ontology,
    annotations, dbt, semantic, decisions). Here, `tst kg build` writes the same shape
    and adds the research layer (strategies, cards, ledger evidence, upstreams).
    """
    try:
        from pf.kg.build import build_graph  # type: ignore[import-not-found]
    except ImportError:
        from tst.kg.build import build_project

        build_project(catalog.GROUP, catalog.PROJECT, parse=True)
        return
    build_graph(catalog.PROJECT_DIR, group=catalog.GROUP, project=catalog.PROJECT)


def run(stages: Iterable[str] = STAGES, budget: int = 3, with_ml: bool = True) -> list[str]:
    _env()
    done = []
    for st in stages:
        if st not in STAGES:
            raise ValueError(f"unknown stage {st!r}; stages: {', '.join(STAGES)}")
        log.info("== %s", st)
        {"ingest": ingest, "transform": transform,
         "science": lambda: science(with_ml), "loop": lambda: loop(budget, with_ml),
         "land": land, "research": research, "graph": graph}[st]()
        done.append(st)
    return done


def warehouse() -> Path:
    return catalog.warehouse_path()
