"""DORA on the dlt platform — Regulation (EU) 2022/2554, where a pipeline can bear it.

A dlt pipeline is an ICT system in DORA's sense, and every source it reads is an
ICT third-party service. This tool covers the parts of the regulation a data
platform can actually carry; the runtime half (retries, fail-closed loads, a
record of every run) is in `pf.runtime.compliance`.

    check      the declaration is complete, and the code lets it be enforced
    register   the Art. 28(3) register of information, one row per dlt source
               plus the warehouse itself — generated from the annotations, so
               a new source cannot be added without appearing in it
    incidents  Art. 17-19: incidents *derived* from `pipeline_runs` — a failure
               streak per pipeline, its duration, and a classification
    drill      Art. 11-12, 24-25: restore each pipeline's state and schemas from
               the destination into an empty working directory, timed against
               the declared RTO, and recorded as evidence

## What this does not decide

Whether an incident is *major* turns on criteria no pipeline can observe —
clients affected, economic impact, reputational impact (Delegated Regulation
(EU) 2024/1772). So `incidents` says "major candidate" when a critical or
important function was down past the declared threshold, and stops there. The
classification is a human's, and so is the notification clock it starts.
"""

from __future__ import annotations

import csv
import io
import shutil
import time
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from pf.capabilities import Capability
from pf.checks import Check, failed, passed, unexercised
from pf.runtime.compliance import CRITICALITY, DORA_FILE, ComplianceError, Dora, layout, load_dora
from pf.tools.spec import Requirement, Tool

ANNOTATIONS = "contracts/annotations.yaml"
REGISTER_FILE = "governance/dora-register.md"
#: Art. 24(6): critical or important functions are tested at least yearly.
DRILL_MAX_AGE_DAYS = 365
DRILL_DIR = "data/.dora-drill"


def sources_of(project_dir: str | Path) -> list[str]:
    """Distinct dlt sources the project's annotations declare."""
    from pf.ontology.annotate import load_annotations

    return sorted({a.source or "raw" for a in load_annotations(Path(project_dir) / ANNOTATIONS)})


def _runs(root: Path | None, group: str, project: str, kind: str) -> list[dict[str, Any]]:
    if root is None:
        return []
    from pf import obs

    try:
        return obs.query(
            "SELECT ts, name, status, duration_ms FROM pipeline_runs "
            'WHERE "group" = ? AND project = ? AND kind = ? ORDER BY name, ts',
            [group, project, kind],
            root=root,
        )
    except Exception:  # noqa: BLE001 — no tracking DB yet is "no runs", not an error
        return []


def _aware(ts: Any) -> datetime:
    """A `pipeline_runs.ts` as an aware datetime.

    `pf.obs` writes `datetime.now(UTC)` into a plain TIMESTAMP column, and
    DuckDB converts an aware value to the session time zone (the machine's) on
    the way in — so a naive value read back is *local* time, not UTC. Reading
    it as UTC skews every comparison with "now" by the UTC offset: an outage
    an hour old measures as zero minutes, or as negative.
    """
    return ts if getattr(ts, "tzinfo", None) else ts.astimezone()


# ----------------------------------------------------------------- check --
def check_project(project_dir: str | Path, group: str = "", project: str = "", dora: Dora | None = None) -> list[Check]:
    d = Path(project_dir)
    if not (d / DORA_FILE).exists():
        return [failed("dora:declared", f"{DORA_FILE} is missing — `pf bootstrap` seeds it")]
    try:
        cfg = dora or load_dora(d)
    except (ComplianceError, ValueError) as exc:
        return [failed("dora:declared", str(exc))]
    out: list[Check] = []
    out.append(
        passed("dora:entity", cfg.entity)
        if cfg.entity
        else failed(
            "dora:entity",
            "no `entity` — the register of information is kept by a financial entity, identified by its LEI",
        )
    )

    srcs = sources_of(d)
    if not srcs:
        out.append(unexercised("dora:register", f"no {ANNOTATIONS} — no sources to register yet"))
    for name in sorted(set(cfg.providers) - set(srcs)):
        out.append(
            failed(
                f"dora:provider:{name}",
                "registered provider with no dlt source — a stale register row is a false statement to a supervisor",
            )
        )
    for src in srcs:
        p = cfg.providers.get(src)
        if p is None:
            out.append(
                failed(f"dora:provider:{src}", "dlt source with no register entry (provider, service, criticality)")
            )
            continue
        gaps = [k for k in ("provider", "service", "criticality") if not getattr(p, k)]
        if p.criticality and p.criticality not in CRITICALITY:
            gaps.append(f"criticality `{p.criticality}` (one of {', '.join(CRITICALITY)})")
        if p.criticality in ("critical", "important"):
            # Art. 28(8): exit strategies for critical or important functions.
            gaps += [k for k in ("data_location", "exit_strategy") if not getattr(p, k)]
        out.append(
            failed(f"dora:provider:{src}", "missing " + ", ".join(gaps))
            if gaps
            else passed(f"dora:provider:{src}", f"{p.provider} · {p.criticality}")
        )

    if cfg.rto_minutes <= 0 or cfg.rpo_minutes <= 0:
        out.append(failed("dora:targets", "rto_minutes and rpo_minutes must be positive"))
    else:
        out.append(passed("dora:targets", f"RTO {cfg.rto_minutes}m · RPO {cfg.rpo_minutes}m"))

    root = layout(d)
    drills = [r for r in _runs(root, group, project, "dora-drill") if r["status"] == "ok"]
    critical = any(p.criticality in ("critical", "important") for p in cfg.providers.values())
    if not drills:
        out.append(unexercised("dora:drill", f"no restore drill recorded — `pf tool dora drill {group} {project}`"))
    else:
        last = max(_aware(r["ts"]) for r in drills)
        age = (datetime.now(UTC) - last).days
        stale = critical and age > DRILL_MAX_AGE_DAYS
        out.append(
            (failed if stale else passed)(
                "dora:drill",
                f"last successful restore drill {age} day(s) ago"
                + (f" — over {DRILL_MAX_AGE_DAYS} for a critical/important function" if stale else ""),
            )
        )

    # Art. 17: an incident is recorded and classified. The record is the run
    # history the runtime writes; the classification is derived from it on
    # every call. Whether a major incident was *reported* (Art. 19) is not
    # something a run history can know, so this never claims it.
    recorded = _runs(root, group, project, "dlt")
    if not recorded:
        out.append(
            unexercised("dora:incidents", "no dlt run recorded yet — the runtime records every run while `dora` is on")
        )
    else:
        by = Counter(i.classification for i in classify_incidents(d, group, project))
        tally = ", ".join(f"{by[k]} {k}" for k in ("major-candidate", "open", "minor") if by[k]) or "no failure streak"
        out.append(
            passed(
                "dora:incidents",
                f"{len(recorded)} run(s) recorded; {tally}"
                + (
                    " — assess each major-candidate against RTS 2024/1772; a major one is notified under Art. 19"
                    if by["major-candidate"]
                    else ""
                ),
            )
        )

    from pf.runtime.engines import scan_project

    bypass = [f for f in scan_project(d) if f.kind == "dlt-bypassed"]
    out.append(
        failed(
            "dora:bypass",
            "; ".join(f"{f.path}:{f.line}" for f in bypass) + " — no retries, fail-closed load or run record there",
        )
        if bypass
        else passed("dora:bypass", "every dlt run goes through the platform runtime")
    )
    return out


# -------------------------------------------------------------- register --
COLUMNS = ("source", "provider", "service", "function", "criticality", "data_location", "exit_strategy", "contract")


def register_rows(project_dir: str | Path, warehouse: Any = None) -> list[dict[str, str]]:
    """One row per dlt source, then the warehouse the pipelines load into."""
    d = Path(project_dir)
    cfg = load_dora(d)
    rows = []
    for src in sources_of(d):
        p = cfg.providers.get(src)
        rows.append({k: (getattr(p, k) if p else "") for k in COLUMNS} | {"source": src})
    if warehouse is not None:
        md = getattr(warehouse, "motherduck", None)
        rows.append(
            {
                "source": "(destination)",
                "provider": "MotherDuck" if md else "DuckDB (local file)",
                "service": "analytical warehouse (dlt destination, dbt target)",
                "function": "storage of every loaded dataset",
                # Every function the pipelines support stops when this does.
                "criticality": "critical",
                "data_location": "" if md else "host running the pipeline",
                "exit_strategy": "dlt destinations are swappable; dbt targets in profiles.yml",
                "contract": "",
            }
        )
    return rows


def render_register(project_dir: str | Path, group: str, project: str, warehouse: Any = None) -> str:
    cfg = load_dora(project_dir)
    rows = register_rows(project_dir, warehouse)
    lines = [
        f"# Register of information (DORA Art. 28(3)) — {group}/{project}",
        "",
        "GENERATED by `pf tool dora register`. Edit `governance/dora.yaml`.",
        "",
        f"- **Financial entity (LEI):** {cfg.entity or '_undeclared_'}",
        f"- **Recovery targets:** RTO {cfg.rto_minutes} min · RPO {cfg.rpo_minutes} min",
        "",
        "| " + " | ".join(c.replace("_", " ") for c in COLUMNS) + " |",
        "|" + "---|" * len(COLUMNS),
    ]
    for r in rows:
        lines.append("| " + " | ".join(r[c] or "**undeclared**" for c in COLUMNS) + " |")
    return "\n".join(lines) + "\n"


def register_csv(project_dir: str | Path, warehouse: Any = None) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(COLUMNS))
    w.writeheader()
    w.writerows(register_rows(project_dir, warehouse))
    return buf.getvalue()


# ------------------------------------------------------------- incidents --
@dataclass(frozen=True)
class Incident:
    pipeline: str
    source: str
    started: datetime
    ended: datetime | None
    failures: int
    criticality: str
    minutes: float
    classification: str  # major-candidate | open | minor


def classify_incidents(
    project_dir: str | Path, group: str, project: str, now: datetime | None = None
) -> list[Incident]:
    """Failure streaks per pipeline, from the runs the runtime recorded.

    A streak opens at the first failed run and closes at the next ok one; a
    streak still open is measured to `now`. Derived on every call — a stored
    classification would survive the evidence that changed it.
    """
    d = Path(project_dir)
    cfg = load_dora(d)
    now = now or datetime.now(UTC)
    out: list[Incident] = []
    open_: dict[str, tuple[datetime, int]] = {}

    def close(name: str, end: datetime | None) -> None:
        start, n = open_.pop(name)
        src = name.removeprefix(f"{project}_")
        crit = (cfg.providers.get(src).criticality if src in cfg.providers else "") or "unassessed"
        minutes = ((end or now) - start).total_seconds() / 60
        if crit in ("critical", "important") and minutes >= cfg.major_after_minutes:
            label = "major-candidate"
        elif end is None:
            label = "open"
        else:
            label = "minor"
        out.append(Incident(name, src, start, end, n, crit, round(minutes, 1), label))

    for r in _runs(layout(d), group, project, "dlt"):
        name, ts = r["name"], _aware(r["ts"])
        if r["status"] != "ok":
            start, n = open_.get(name, (ts, 0))
            open_[name] = (start, n + 1)
        elif name in open_:
            close(name, ts)
    for name in list(open_):
        close(name, None)
    return sorted(out, key=lambda i: i.started)


# ----------------------------------------------------------------- drill --
@dataclass(frozen=True)
class Drill:
    pipeline: str
    restored: bool
    seconds: float
    schemas: tuple[str, ...]
    tables: int
    detail: str = ""


def restore_drill(
    project_dir: str | Path, warehouse: Any, group: str, project: str, record: bool = True
) -> list[Drill]:
    """Prove each pipeline can be rebuilt from the destination alone.

    The disaster this rehearses is the one dlt is designed around: the machine
    that ran the pipeline is gone, and with it the local working directory. A
    fresh pipeline of the same name pointed at the same destination must
    recover its state (incremental cursors) and schemas from what dlt stored
    there — otherwise the next run reloads from scratch, or silently skips.
    """
    from pf.runtime.dlt_runtime import build_pipeline
    from pf.runtime.quack import write_window

    d = Path(project_dir)
    cfg = load_dora(d)
    work = d / DRILL_DIR
    out: list[Drill] = []
    for src in sources_of(d):
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        p = build_pipeline(warehouse, src, src, pipelines_dir=str(work))
        t0 = time.monotonic()
        try:
            with write_window(None if warehouse.motherduck else warehouse.path):
                p.sync_destination()
            schemas = tuple(sorted(p.schema_names))
            tables = sum(len(p.schemas[s].data_table_names()) for s in schemas)
            ok = bool(schemas) and int(p.state.get("_state_version", 0)) > 0
            detail = "" if ok else "no state or schema stored in the destination"
        except Exception as exc:  # noqa: BLE001 — a failed restore is the finding
            schemas, tables, ok, detail = (), 0, False, type(exc).__name__
        secs = time.monotonic() - t0
        if ok and secs > cfg.rto_minutes * 60:
            ok, detail = False, f"restore took {secs:.0f}s, over the {cfg.rto_minutes}m RTO"
        out.append(Drill(p.pipeline_name, ok, round(secs, 2), schemas, tables, detail))
        if record and (root := layout(d)) is not None:
            from pf import obs

            obs.record_pipeline_run(
                group=group,
                project=project,
                kind="dora-drill",
                name=p.pipeline_name,
                status="ok" if ok else "failed",
                rows=tables,
                duration_ms=int(secs * 1000),
                message=detail,
                root=root,
            )
    shutil.rmtree(work, ignore_errors=True)
    return out


# -------------------------------------------------------------- bootstrap --
def bootstrap_project(root: Path, group: str, project: str, project_dir: Path, config: dict[str, Any]) -> Any:
    from pf.scaffold.bootstrap import StepResult

    checks = check_project(project_dir, group, project)
    bad = [c for c in checks if c.status == "fail"]
    return StepResult(
        "dora",
        "ok",
        f"{len(bad)} finding(s) — `pf tool dora check {group} {project}`" if bad else f"{len(checks)} check(s) pass",
    )


# ------------------------------------------------------------- capability --
DORA_TEMPLATE = """\
# DORA declaration — {{group}}/{{project}}
#
# Regulation (EU) 2022/2554. Read by the dlt runtime on every run while the
# `dora` tool is enabled in tools.yaml (pf.runtime.compliance), and by
# `pf tool dora check|register|incidents|drill`. Seeded once; yours to edit.
version: 1

# The financial entity keeping the register, by LEI.
entity: ""

# Art. 28(3): one entry per dlt source in contracts/annotations.yaml.
# criticality: critical | important | standard. critical and important also
# need data_location and exit_strategy (Art. 28(8)).
providers: {}
#  stripe:
#    provider: Stripe Payments Europe Ltd
#    service: payments REST API
#    function: revenue recognition input
#    criticality: important
#    data_location: IE
#    exit_strategy: replay from the bank settlement files; source swap documented in RUNBOOK
#    contract: MSA-2025-014

# Art. 11-12. A restore drill slower than rto_minutes fails.
resilience:
  rto_minutes: 240
  rpo_minutes: 1440
  # Pinned on dlt's HTTP client for every run (env outranks .dlt/config.toml).
  request_max_attempts: 5
  request_backoff_factor: 1
  request_timeout: 60
  request_max_retry_delay: 300

# Art. 18. An outage of a critical/important function longer than this is a
# major-incident *candidate*; the classification itself is a human decision.
incidents:
  major_after_minutes: 120
"""

DORA_DOCS = """\
# DORA — {{group}}/{{project}}

Enabled by the `dora` tool. The declaration is `governance/dora.yaml`; the dlt
runtime enforces the resilience settings on every run, so no source has to.

## On every dlt run

- dlt's HTTP client gets the declared retries, back-off and timeouts, and a
  terminally failed load job fails the run (no partial loads).
- The run is recorded in `pipeline_runs` — ok or failed, with its duration.

## Commands

    pf tool dora check {{group}} {{project}}       declaration complete? drill recent?
    pf tool dora register {{group}} {{project}}    write governance/dora-register.md (Art. 28(3))
    pf tool dora incidents {{group}} {{project}}   failure streaks, classified (Art. 17-18)
    pf tool dora drill {{group}} {{project}}       restore state + schemas from the destination (Art. 24)

A *major-candidate* incident is a critical/important source down past
`major_after_minutes`. Confirm it against Delegated Regulation (EU) 2024/1772
(clients, economic impact, data loss); if major, the initial notification is
due within 4 hours of classification and no later than 24 hours from
detection, the intermediate report within 72 hours, the final within a month.
Check those deadlines against your competent authority's current guidance.
"""

CAPABILITY = Capability(
    name="dora",
    description="DORA on dlt: ICT third-party register, fail-closed loads with "
    "pinned retries, derived incident register, restore drills.",
    files={DORA_FILE: DORA_TEMPLATE, "docs/dora.md": DORA_DOCS},
    preserve=(DORA_FILE,),
    settings={
        "permissions": {
            "allow": [
                "Bash(pf tool dora check:*)",
                "Bash(pf tool dora register:*)",
                "Bash(pf tool dora incidents:*)",
            ]
        }
    },
    gate={"impact_required": [f"**/{DORA_FILE}"]},
)

TOOL = Tool(
    name="dora",
    title="DORA (dlt)",
    summary="ICT third-party register, fail-closed loads, derived incident "
    "classification and restore drills for dlt pipelines.",
    url="https://eur-lex.europa.eu/eli/reg/2022/2554/oj",
    scope=frozenset({"project", "group"}),
    capability=CAPABILITY,
    default_enabled=False,
    offline=True,
    requires=(Requirement("python", "dlt", "uv sync"),),
    bootstrap="pf.tools.dora:bootstrap_project",
    commands="pf.tools.dora:register_commands",
    stack_layer={
        "layer": "governance",
        "title": "DORA (dlt runtime)",
        "upstream": "dlt",
        "toolkits": ["dlt-ingest"],
        "artefacts": DORA_FILE,
        "node_kinds": [],
    },
)


# -------------------------------------------------------------------- cli --
def register_commands(app: Any) -> None:
    """Attach `pf tool dora ...`. Imported lazily by the CLI."""
    import typer
    from rich.console import Console

    console = Console()
    d_app = typer.Typer(help="DORA on dlt: register, incidents, restore drills.")

    def _ctx(group: str, project: str) -> tuple[Path, Any]:
        from pf.cli import pdir
        from pf.runtime.warehouse import Warehouse

        d = pdir(group, project)
        return d, Warehouse.for_project(d, group, project)

    @d_app.command("check")
    def cmd_check(group: str, project: str) -> None:
        """Is the declaration complete, and is the evidence current?"""
        d, _ = _ctx(group, project)
        checks = check_project(d, group, project)
        for c in checks:
            mark = {"pass": "[green]✓[/]", "fail": "[red]✗[/]"}.get(c.status, "[yellow]?[/]")
            console.print(f"{mark} {c.name}  [dim]{c.evidence}[/]")
        raise typer.Exit(1 if any(c.status == "fail" for c in checks) else 0)

    @d_app.command("register")
    def cmd_register(
        group: str, project: str, csv_out: Path = typer.Option(None, "--csv", help="also write CSV here")
    ) -> None:
        """Write governance/dora-register.md — the Art. 28(3) register."""
        d, wh = _ctx(group, project)
        out = d / REGISTER_FILE
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_register(d, group, project, wh), encoding="utf-8")
        console.print(f"[green]✓[/] {out}")
        if csv_out:
            csv_out.write_text(register_csv(d, wh), encoding="utf-8")
            console.print(f"[green]✓[/] {csv_out}")

    @d_app.command("incidents")
    def cmd_incidents(
        group: str, project: str, days: int = typer.Option(90, "--days", help="look-back window")
    ) -> None:
        """Failure streaks per pipeline, classified against the declaration."""
        d, _ = _ctx(group, project)
        since = datetime.now(UTC) - timedelta(days=days)
        rows = [i for i in classify_incidents(d, group, project) if i.started >= since]
        if not rows:
            console.print(f"[green]✓[/] no failed dlt runs recorded in {days} day(s)")
            return
        for i in rows:
            mark = {"major-candidate": "[red]![/]", "open": "[yellow]●[/]"}.get(i.classification, "·")
            console.print(
                f"{mark} {i.classification:15} {i.pipeline}  {i.criticality:10} "
                f"{i.minutes}m  {i.failures} failed run(s)  from {i.started:%Y-%m-%d %H:%M}"
            )

    @d_app.command("drill")
    def cmd_drill(group: str, project: str) -> None:
        """Restore every pipeline's state and schemas from the destination, timed."""
        d, wh = _ctx(group, project)
        res = restore_drill(d, wh, group, project)
        for r in res:
            mark = "[green]✓[/]" if r.restored else "[red]✗[/]"
            console.print(
                f"{mark} {r.pipeline}  {r.seconds}s  {len(r.schemas)} schema(s) · "
                f"{r.tables} table(s)  [dim]{r.detail}[/]"
            )
        raise typer.Exit(0 if res and all(r.restored for r in res) else 1)

    app.add_typer(d_app, name="dora")


__all__ = [
    "CAPABILITY",
    "TOOL",
    "Drill",
    "Incident",
    "check_project",
    "classify_incidents",
    "register_csv",
    "register_rows",
    "render_register",
    "restore_drill",
]
