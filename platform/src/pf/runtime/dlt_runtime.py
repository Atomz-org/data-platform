"""dlt pipeline factory. Projects declare annotated sources; the platform owns
destination wiring, naming, schema contracts and annotation export.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from pf.ontology.annotate import export_annotations
from pf.runtime.warehouse import Warehouse

# Contract applied to every pipeline unless a source overrides it. `evolve` on
# columns keeps ingestion resilient; `freeze` on tables stops a renamed endpoint
# silently creating a parallel table nobody models.
DEFAULT_CONTRACT = {"tables": "evolve", "columns": "evolve", "data_type": "freeze"}
STRICT_CONTRACT = {"tables": "freeze", "columns": "freeze", "data_type": "freeze"}


def build_pipeline(warehouse: Warehouse, source_name: str, dataset: str | None = None,
                   pipelines_dir: str | None = None):
    """Create a dlt pipeline targeting the project's DuckDB file.

    `pipelines_dir` relocates dlt's local working state; `pf tool dora drill`
    uses an empty one to prove the state can be recovered from the destination.
    """
    import dlt  # imported lazily so the platform works without the data extra

    return dlt.pipeline(
        pipeline_name=f"{warehouse.project}_{source_name}",
        destination=dlt.destinations.duckdb(str(warehouse.path)),
        dataset_name=dataset or source_name,
        pipelines_dir=pipelines_dir,
        progress=None,
    )


def run_source(
    warehouse: Warehouse,
    source: Any,
    source_name: str,
    dataset: str | None = None,
    contract: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run one annotated source and return a compact load summary."""
    # dlt opens the duckdb file directly rather than through `Warehouse.connect`,
    # so on a checkout that has never been seeded it fails in `_sync_destination`
    # with a DestinationConnectionError blaming credentials for a missing `data/`.
    # For the same reason it is a writer the quack server cannot see coming:
    # the write window below yields the file for the load and re-serves after.
    import time

    from pf.runtime import compliance
    from pf.runtime.quack import write_window

    # GDPR and DORA bind here, not in each project's source code: a source file
    # cannot forget an obligation it never had to remember. A project with
    # neither tool enabled gets an empty `Regimes` and runs exactly as before.
    regimes = compliance.regimes_for(warehouse.path.parent.parent, warehouse.group, warehouse.project)
    started = time.monotonic()
    try:
        pseudonymised = compliance.prepare_source(source, regimes)
    except compliance.ComplianceError as exc:
        # A load refused before extraction (no pseudonymisation key, say) is
        # still a feed that did not arrive: DORA records it like any failure.
        compliance.record_run(regimes, pipeline=f"{warehouse.project}_{source_name}", status="failed",
                              rows=0, started=started, error=exc)
        raise

    warehouse.ensure_dir()
    with compliance.dlt_environment(regimes):
        pipeline = build_pipeline(warehouse, source_name, dataset)
        try:
            with write_window(warehouse.path):
                info = pipeline.run(source, schema_contract=contract or DEFAULT_CONTRACT)
        except Exception as exc:
            compliance.record_run(
                regimes, pipeline=pipeline.pipeline_name, status="failed", rows=0, started=started, error=exc
            )
            raise
    rows = row_counts(pipeline)
    compliance.record_run(
        regimes, pipeline=pipeline.pipeline_name, status="ok", rows=sum(rows.values()), started=started
    )
    out = {
        "pipeline": pipeline.pipeline_name,
        "dataset": pipeline.dataset_name,
        "load_ids": list(getattr(info, "loads_ids", []) or []),
        "destination": "duckdb",
        "rows": rows,
    }
    if pseudonymised:
        out["pseudonymised"] = pseudonymised
    return out


def row_counts(pipeline: Any) -> dict[str, int]:
    """Rows per data table in the pipeline's dataset, read back after the load.

    A load report says what dlt wrote, not what is there: a resource that
    yielded nothing loads green and leaves an empty table for dbt to build marts
    over. Read through dlt's own dataset API so it holds for every destination.
    Empty on any failure — the count is a check, never the thing that fails.
    """
    try:
        return {str(t): int(n) for t, n in pipeline.dataset().row_counts().fetchall()}
    except Exception:  # noqa: BLE001
        return {}


def export_project_annotations(project_dir: str | Path) -> Path:
    """Write contracts/annotations.yaml from every annotation registered by import."""
    return export_annotations(Path(project_dir) / "contracts" / "annotations.yaml")


def collect_sources(module: Any) -> dict[str, Any]:
    """Return every dlt resource/source in a module that carries an annotation."""
    out: dict[str, Any] = {}
    for name in dir(module):
        obj = getattr(module, name)
        if getattr(obj, "__pf_annotation__", None) is not None:
            out[getattr(obj, "name", name)] = obj
    return out


def monitors_for(annotations: Iterable[Any]) -> list[dict[str, Any]]:
    """Generate statistical monitors from ontology roles.

    This is what catches "revenue is 30% below the same weekday last month" —
    the failure dbt's deterministic tests never see.
    """
    monitors: list[dict[str, Any]] = []
    for ann in annotations:
        for col, role in ann.roles.items():
            match role:
                case "event_time":
                    monitors.append(
                        {"resource": ann.resource, "column": col, "kind": "freshness", "params": {"max_lag_hours": 26}}
                    )
                case "money_amount":
                    monitors.append(
                        {
                            "resource": ann.resource,
                            "column": col,
                            "kind": "sum_drift",
                            "params": {"baseline_weeks": 4, "tolerance_pct": 30},
                        }
                    )
                case "status_enum":
                    monitors.append(
                        {
                            "resource": ann.resource,
                            "column": col,
                            "kind": "category_drift",
                            "params": {"alert_on_new": True},
                        }
                    )
                case "natural_key" | "surrogate_key":
                    monitors.append(
                        {
                            "resource": ann.resource,
                            "column": col,
                            "kind": "row_count_band",
                            "params": {"baseline_days": 14, "tolerance_pct": 40},
                        }
                    )
    return monitors
