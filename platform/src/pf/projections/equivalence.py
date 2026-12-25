"""Equivalence gate: every compiled report query against its semantic definition.

`pf report build` compiles each metric to SQL itself (`evidence._metric_sql`), a
subset of MetricFlow re-implemented so a page can run against an extract with no
MetricFlow behind it. Two compilers of one definition drift without telling
anyone. A page whose number disagrees with `pf ask` passes the build, passes
`pf report audit`, and renders, because nothing ever compared the two.

This compares them. For each metric the report renders, it runs the compiled
query against the warehouse and rolls it to one row per day with the rule the
pages themselves apply (`evidence._rollup_sql`). It then asks MetricFlow for the
same metric at `metric_time__day`. MetricFlow is the oracle because it reads the
definition; the compiled query is the copy.

`pf report equivalence <group> <project>` runs it; the semantic e2e chain of the
Agentic-Data-Platform fork is the step this takes over (dbt build, then semantic
compile, then this, then the BI build).

Three outcomes per metric:

* `match`: the same days, and every value within tolerance.
* `mismatch`: a day one side has and the other does not, a value that differs,
  or a compiled series finer than a day for a metric no page may re-aggregate.
* `unverified`: one side could not be computed. Reported, not failed, unless the
  caller is strict: a gate that fails on "could not run" teaches people to skip it.
"""

from __future__ import annotations

import csv
import json
import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from pf.projections import evidence

#: One day's value, by ISO date.
Series = dict[str, float | None]
#: The oracle: a metric name to its series at day grain. Raises `OracleError`.
Oracle = Callable[[str], Series]

#: Floats summed in a different order differ in the last bits; a definition that
#: disagrees differs by far more than this.
REL_TOL = 1e-6
ABS_TOL = 1e-9
#: Days listed per mismatching metric; the count is always given in full.
SHOWN = 5


class EquivalenceError(Exception):
    """The gate cannot run at all: no manifest, or no warehouse."""


class OracleError(Exception):
    """MetricFlow could not answer for one metric."""


@dataclass
class Diff:
    day: str
    compiled: float | None
    oracle: float | None

    def to_dict(self) -> dict[str, Any]:
        return {"day": self.day, "compiled": self.compiled, "oracle": self.oracle}


@dataclass
class MetricResult:
    metric: str
    status: str  # match | mismatch | unverified
    days: int = 0
    diffs: list[Diff] = field(default_factory=list)
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric": self.metric,
            "status": self.status,
            "days": self.days,
            "reason": self.reason,
            "diffs": [d.to_dict() for d in self.diffs],
        }


@dataclass
class Report:
    results: list[MetricResult]
    #: Metrics MetricFlow computes and the report does not render: nothing to compare.
    skipped: list[str] = field(default_factory=list)

    def by_status(self, status: str) -> list[MetricResult]:
        return [r for r in self.results if r.status == status]

    def ok(self, strict: bool = False) -> bool:
        if self.by_status("mismatch"):
            return False
        return not (strict and self.by_status("unverified"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok(),
            "results": [r.to_dict() for r in self.results],
            "skipped": self.skipped,
            "counts": {s: len(self.by_status(s)) for s in ("match", "mismatch", "unverified")},
        }


# ------------------------------------------------------------- compiled ----
def _schemas(sm: dict[str, Any], mdl: dict[str, Any]) -> dict[str, str]:
    """Physical schema per model alias. The semantic manifest's own relation
    first, since it names exactly what MetricFlow reads; the MDL as fallback."""
    out = {
        m["name"]: m["tableReference"]["schema"]
        for m in mdl.get("models") or []
        if (m.get("tableReference") or {}).get("schema")
    }
    for model in sm.get("semantic_models") or []:
        rel = model.get("node_relation") or {}
        alias = rel.get("alias") or model.get("name")
        if rel.get("schema_name"):
            out[alias] = rel["schema_name"]
    return out


def _num(v: Any) -> float | None:
    if v is None:
        return None
    if isinstance(v, Decimal):
        return float(v)
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def compiled_series(con: Any, spec: evidence.MetricSpec, schema: str) -> tuple[Series, str]:
    """The compiled query rolled to day grain the way a page rolls it.

    Returns the series and, when there is one, the reason it is not comparable.
    A metric that may not be re-aggregated (`rollup == "none"`) is compared row
    for row: two rows on one day mean the compiled query is finer than a day,
    so a page would show values MetricFlow never produces.
    """
    query = f"({evidence._metric_sql(spec, schema)})"
    rollup = evidence._rollup_sql(spec)
    if rollup is None:
        rows = con.execute(
            f"select cast(metric_time as date) as day, count(*), min({spec.name}) "
            f"from {query} as q group by 1 order by 1"
        ).fetchall()
        finer = [str(r[0]) for r in rows if r[1] > 1]
        series = {str(r[0]): _num(r[2]) for r in rows}
        if finer:
            return series, (
                f"compiled below day grain on {len(finer)} day(s), "
                f"and {spec.rollup or 'this metric'} cannot be re-aggregated"
            )
        return series, ""
    rows = con.execute(
        f"select cast(metric_time as date) as day, {rollup} from {query} as q group by 1 order by 1"
    ).fetchall()
    return {str(r[0]): _num(r[1]) for r in rows}, ""


# --------------------------------------------------------------- oracle ----
def read_mf_csv(path: Path, metric: str) -> Series:
    """MetricFlow's `--csv` output as a day series."""
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        cols = reader.fieldnames or []
        time_col = next((c for c in cols if c.startswith("metric_time")), None)
        if time_col is None or metric not in cols:
            raise OracleError(f"{metric}: MetricFlow wrote no metric_time/{metric} columns")
        out: Series = {}
        for row in reader:
            day = (row.get(time_col) or "")[:10]
            if day:
                out[day] = _num(row.get(metric) or None)
        return out


def mf_oracle(project_dir: Path) -> Oracle:
    """Ask MetricFlow, one metric at a time, writing under `transform/target/`."""
    from pf.runtime import dbt_runtime

    out_dir = Path(project_dir) / "transform" / "target" / "equivalence"

    def ask(metric: str) -> Series:
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{metric}.csv"
        path.unlink(missing_ok=True)
        proc = dbt_runtime.mf(
            project_dir,
            "query",
            "--metrics",
            metric,
            "--group-by",
            "metric_time__day",
            "--order",
            "metric_time__day",
            "--csv",
            str(path),
        )
        if proc.returncode != 0 or not path.exists():
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-1:]
            raise OracleError(f"mf query exited {proc.returncode}" + (f": {tail[0][:200]}" if tail else ""))
        return read_mf_csv(path, metric)

    return ask


# -------------------------------------------------------------- compare ----
def same(a: float | None, b: float | None, rel_tol: float = REL_TOL, abs_tol: float = ABS_TOL) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return math.isclose(a, b, rel_tol=rel_tol, abs_tol=abs_tol)


def compare(metric: str, compiled: Series, oracle: Series, rel_tol: float = REL_TOL, reason: str = "") -> MetricResult:
    """Day by day. A day one side leaves out and a day it returns as NULL say
    the same thing, no value: a ratio over an empty numerator comes back as a
    NULL row from both compilers, while a filtered simple metric drops the
    day. Treating the two as different would fail on how a row is spelled. A
    NULL against a 0 is a real difference: the page draws a gap, not a zero."""
    days = sorted(d for d in set(compiled) | set(oracle) if compiled.get(d) is not None or oracle.get(d) is not None)
    diffs = [Diff(d, compiled.get(d), oracle.get(d)) for d in days if not same(compiled.get(d), oracle.get(d), rel_tol)]
    if not diffs and not reason:
        return MetricResult(metric, "match", days=len(days))
    parts = [reason] if reason else []
    only_compiled = sum(1 for d in diffs if d.oracle is None)
    only_oracle = sum(1 for d in diffs if d.compiled is None)
    differ = len(diffs) - only_compiled - only_oracle
    if differ:
        parts.append(f"{differ} day(s) differ")
    if only_oracle:
        parts.append(f"{only_oracle} day(s) valued only by MetricFlow")
    if only_compiled:
        parts.append(f"{only_compiled} day(s) valued only by the compiled query")
    return MetricResult(metric, "mismatch", days=len(days), diffs=diffs, reason="; ".join(parts))


# ------------------------------------------------------------------ run ----
def check(
    project_dir: str | Path,
    group: str,
    project: str,
    metrics: Iterable[str] = (),
    oracle: Oracle | None = None,
    rel_tol: float = REL_TOL,
) -> Report:
    """Compare every rendered metric (or the ones named) with MetricFlow."""
    from pf.runtime.warehouse import Warehouse

    root = Path(project_dir)
    sm, mdl = evidence._load(root)
    if not sm:
        raise EquivalenceError("no transform/target/semantic_manifest.json: `pf seed` (or `dbt parse`) writes it")
    wh = Warehouse.for_project(root, group, project)
    if not wh.motherduck and not wh.path.exists():
        raise EquivalenceError(f"no warehouse at {wh.path}: `pf seed {group} {project}` builds it")

    skipped: list[str] = []
    specs = evidence.collect_metrics(root, skipped)
    wanted = set(metrics)
    if wanted:
        known = {s.name for s in specs} | set(skipped)
        unknown = sorted(wanted - known)
        if unknown:
            raise EquivalenceError(f"no such metric: {', '.join(unknown)}")
        specs = [s for s in specs if s.name in wanted]
        skipped = [m for m in skipped if m in wanted]
    schemas = _schemas(sm, mdl)

    # Every compiled series first, then MetricFlow: mf opens the DuckDB file
    # through dbt's adapter, which a connection held open here would block.
    compiled: dict[str, tuple[Series, str] | str] = {}
    with wh.connect(read_only=True) as con:
        for spec in specs:
            if not spec.time_column:
                compiled[spec.name] = "no time dimension to compare by"
            elif spec.model not in schemas:
                compiled[spec.name] = f"model {spec.model} is in no semantic model or MDL"
            else:
                try:
                    compiled[spec.name] = compiled_series(con, spec, schemas[spec.model])
                except Exception as exc:  # noqa: BLE001 — reported per metric
                    compiled[spec.name] = f"compiled query failed: {str(exc).splitlines()[0][:200]}"

    ask = oracle or mf_oracle(root)
    results: list[MetricResult] = []
    for spec in specs:
        got = compiled[spec.name]
        if isinstance(got, str):
            results.append(MetricResult(spec.name, "unverified", reason=got))
            continue
        try:
            truth = ask(spec.name)
        except OracleError as exc:
            results.append(MetricResult(spec.name, "unverified", reason=str(exc)))
            continue
        series, reason = got
        results.append(compare(spec.name, series, truth, rel_tol, reason))
    return Report(results=results, skipped=sorted(skipped))


def render(report: Report) -> list[str]:
    """Plain lines for the CLI; markup stays in the CLI."""
    lines = []
    for r in report.results:
        mark = {"match": "✓", "mismatch": "✗", "unverified": "?"}[r.status]
        detail = f"{r.days} day(s)" if r.status == "match" else r.reason
        lines.append(f"{mark} {r.metric}: {detail}")
        for d in r.diffs[:SHOWN]:
            lines.append(f"    {d.day}  compiled={d.compiled}  metricflow={d.oracle}")
        if len(r.diffs) > SHOWN:
            lines.append(f"    … {len(r.diffs) - SHOWN} more")
    return lines


def dumps(report: Report) -> str:
    return json.dumps(report.to_dict(), indent=2)
