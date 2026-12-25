"""GDPR on the dlt platform — declared per project, enforced at ingest.

The runtime half lives in `pf.runtime.compliance`: while this tool is enabled,
every dlt run pseudonymises PII columns before they reach a load package, and
clears the copies dlt keeps by default. This module is the other half — the
obligations that are not a property of one run:

    check      the declaration is complete enough to be true (Art. 5, 30, 44)
    ropa       the Art. 30(1) record of processing, generated, never hand-kept
    erase      Art. 17 — every copy of one subject, raw *and* derived, located
               from the ontology roles and dbt's column meta, then deleted
    access     Art. 15 — the same lookup, exported to a file
    retention  Art. 5(1)(e) — rows past their declared retention, purged

## Why erasure walks the manifest, not only the raw tables

A raw delete followed by a rebuild is the obvious design and it is wrong twice.
An **incremental** model never re-reads rows it already merged, and a
**snapshot** exists precisely to keep what the source no longer has. Both keep
the subject after the raw rows are gone, and nothing downstream would notice.
So the plan names every warehouse table whose dbt column meta carries a PII
role, deletes in place, and refuses to run at all when no manifest exists —
"we deleted what we could find" is not an erasure.

## What is never written down

The audit record of an erasure (`pf.provenance`) carries the request id, counts
and table names — never the identifier. A log of who asked to be forgotten,
keyed by their email, is a new copy of exactly the data being erased.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pf.capabilities import Capability
from pf.checks import Check, failed, passed, unexercised
from pf.runtime.compliance import (
    GDPR_FILE,
    LAWFUL_BASES,
    PSEUDONYMISE_MODES,
    ComplianceError,
    Gdpr,
    _norm_ident,
    layout,
    load_gdpr,
    normalise,
    pseudonym,
    resolve_key,
)
from pf.tools.spec import Requirement, Tool

ANNOTATIONS = "contracts/annotations.yaml"
MANIFEST = "transform/target/manifest.json"
ROPA_FILE = "governance/ropa.md"


# ---------------------------------------------------------------- inputs --
def _annotations(project_dir: Path) -> list[Any]:
    from pf.ontology.annotate import load_annotations

    return load_annotations(Path(project_dir) / ANNOTATIONS)


def _pii_roles() -> set[str]:
    from pf.ontology.model import load_ontology

    return load_ontology().pii_roles()


def _manifest(project_dir: Path) -> dict[str, Any] | None:
    p = Path(project_dir) / MANIFEST
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _column_meta(col: dict[str, Any]) -> dict[str, Any]:
    """dbt moved column `meta` under `config` in 1.10; read both."""
    return {**(col.get("meta") or {}), **((col.get("config") or {}).get("meta") or {})}


def _target_name(col: str, role: str, rename: dict[str, str]) -> str:
    from pf.runtime.staging import _target_name as staged

    return staged(col, role, rename)


# ----------------------------------------------------------------- check --
def check_project(project_dir: str | Path, gdpr: Gdpr | None = None) -> list[Check]:
    """Every finding about the declaration. Only `fail` should block."""
    d = Path(project_dir)
    if not (d / GDPR_FILE).exists():
        return [failed("gdpr:declared", f"{GDPR_FILE} is missing — `pf bootstrap` seeds it")]
    try:
        g = gdpr or load_gdpr(d)
    except ComplianceError as exc:
        return [failed("gdpr:declared", str(exc))]
    out: list[Check] = []

    out.append(
        passed("gdpr:controller", g.controller)
        if g.controller
        else failed(
            "gdpr:controller", "no `controller` — Art. 30(1)(a) needs the legal entity responsible for the processing"
        )
    )

    if g.pseudonymise not in PSEUDONYMISE_MODES:
        out.append(failed("gdpr:pseudonymise", f"`{g.pseudonymise}` is not one of {', '.join(PSEUDONYMISE_MODES)}"))
    elif g.pseudonymise == "none":
        out.append(
            failed(
                "gdpr:pseudonymise",
                "PII lands raw. Set `pseudonymise: hmac` (Art. 25, 32), or `drop` for columns nothing downstream needs",
            )
        )
    else:
        out.append(passed("gdpr:pseudonymise", f"{g.pseudonymise} at ingest"))

    region = g.destination_region
    if not region:
        out.append(
            failed(
                "gdpr:residency", "no `destination_region` — a transfer nobody declared cannot be checked (Chapter V)"
            )
        )
    elif region not in g.residency:
        out.append(
            failed(
                "gdpr:residency",
                f"warehouse in {region}, outside "
                f"{', '.join(g.residency)}. Add the region to `residency` only "
                f"with an adequacy decision or SCCs on file",
            )
        )
    else:
        out.append(passed("gdpr:residency", f"{region} ∈ {', '.join(g.residency)}"))

    anns = _annotations(d)
    if not anns:
        out.append(
            unexercised("gdpr:records", f"no {ANNOTATIONS} — nothing says which resources carry personal data yet")
        )
        return out

    roles = _pii_roles()
    by_name = {a.resource: a for a in anns}
    for name in sorted(set(g.activities) - set(by_name)):
        out.append(
            failed(
                f"gdpr:record:{name}",
                "activity names a resource no annotation declares — a record of processing that describes nothing",
            )
        )

    for ann in sorted(anns, key=lambda a: a.resource):
        pii = {c: r for c, r in ann.roles.items() if r in roles}
        if not pii:
            continue
        name, act = ann.resource, g.activity(ann.resource)
        cols = ", ".join(sorted(pii))
        if act is None:
            out.append(
                failed(
                    f"gdpr:record:{name}",
                    f"carries PII ({cols}) with no activity: purpose, lawful_basis and retention_days",
                )
            )
            continue
        gaps = [
            k
            for k, v in (
                ("purpose", act.purpose),
                ("lawful_basis", act.lawful_basis),
                ("retention_days", act.retention_days),
            )
            if not v
        ]
        if act.lawful_basis and act.lawful_basis not in LAWFUL_BASES:
            gaps.append(f"lawful_basis `{act.lawful_basis}` (one of {', '.join(LAWFUL_BASES)})")
        out.append(
            failed(f"gdpr:record:{name}", "missing " + ", ".join(gaps))
            if gaps
            else passed(f"gdpr:record:{name}", f"{act.lawful_basis}: {act.purpose}")
        )
        if act.retention_days and "event_time" not in ann.roles.values():
            out.append(
                failed(
                    f"gdpr:retention:{name}",
                    f"retention of {act.retention_days} days with no `event_time` column — nothing to age rows by",
                )
            )
        for col, why in sorted(act.raw_allowed.items()):
            if not why:
                out.append(
                    failed(
                        f"gdpr:raw:{name}.{col}",
                        "raw_allowed without a reason — still pseudonymised until one is written",
                    )
                )

    from pf.runtime.engines import scan_project

    bypass = [f for f in scan_project(d) if f.kind == "dlt-bypassed"]
    out.append(
        failed(
            "gdpr:bypass",
            "; ".join(f"{f.path}:{f.line}" for f in bypass)
            + " — dlt run outside pf.runtime.dlt_runtime, so nothing is "
            "pseudonymised there",
        )
        if bypass
        else passed("gdpr:bypass", "every dlt run goes through the platform runtime")
    )
    return out


# ------------------------------------------------------------------ ropa --
_ROLE_WORDS = {
    "pii_email": "email address",
    "pii_name": "name",
    "pii_phone": "phone number",
    "pii_address": "postal address",
}


def render_ropa(project_dir: str | Path, group: str, project: str) -> str:
    """Art. 30(1) record of processing, from the declaration and the annotations."""
    d = Path(project_dir)
    g = load_gdpr(d)
    roles = _pii_roles()
    lines = [
        f"# Record of processing activities — {group}/{project}",
        "",
        ("GENERATED by `pf tool gdpr ropa` from `governance/gdpr.yaml` and "
         "`contracts/annotations.yaml`. Edit those, not this."),
        "",
        f"- **Controller:** {g.controller or '_undeclared_'}",
        f"- **DPO / contact:** {g.dpo or '_undeclared_'}",
        f"- **Storage location:** {g.destination_region or '_undeclared_'} (permitted: {', '.join(g.residency)})",
        "- **Technical measures:** "
        + {
            "hmac": "PII pseudonymised at ingest (keyed HMAC-SHA256, key held "
            "outside the warehouse); dlt load packages and staging copies "
            "cleared after each load",
            "drop": "PII columns dropped at ingest; dlt load packages and staging copies cleared after each load",
            "none": "none declared — PII lands raw",
        }.get(g.pseudonymise, g.pseudonymise),
        "",
        "| Resource | Data subjects | Personal data | Purpose | Lawful basis | Recipients | Retention |",
        "|---|---|---|---|---|---|---|",
    ]
    for ann in sorted(_annotations(d), key=lambda a: a.resource):
        pii = sorted({_ROLE_WORDS.get(r, r) for r in ann.roles.values() if r in roles})
        if not pii:
            continue
        act = g.activity(ann.resource)
        lines.append(
            "| "
            + " | ".join(
                [
                    f"`{ann.source}.{ann.resource}`",
                    ann.concept,
                    ", ".join(pii),
                    (act.purpose if act else "") or "**undeclared**",
                    (act.lawful_basis if act else "") or "**undeclared**",
                    ", ".join(act.recipients) if act and act.recipients else "internal only",
                    f"{act.retention_days} days" if act and act.retention_days else "**undeclared**",
                ]
            )
            + " |"
        )
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- copies --
@dataclass
class Target:
    """One table that may hold the subject, and how to find them in it."""

    schema: str
    table: str
    column: str
    role: str
    kind: str  # raw | derived
    rows: int = 0

    @property
    def relation(self) -> str:
        return f"{_q(self.schema)}.{_q(self.table)}"


@dataclass
class Plan:
    targets: list[Target] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    load_files: list[Path] = field(default_factory=list)

    @property
    def rows(self) -> int:
        return sum(t.rows for t in self.targets)

    @property
    def complete(self) -> bool:
        return not self.gaps


def _q(ident: str) -> str:
    return '"' + str(ident).replace('"', '""') + '"'


def _comparable(column: str) -> str:
    return f"lower(regexp_replace(trim(CAST({_q(column)} AS VARCHAR)), '\\s+', ' ', 'g'))"


def _predicate(t: Target, value: str, key: bytes | None) -> tuple[str, list[Any]]:
    """Match the raw form *and* the pseudonym: rows loaded before pseudonymisation
    was switched on are still copies of the subject."""
    if t.role == "pii_phone":
        expr = f"regexp_replace(CAST({_q(t.column)} AS VARCHAR), '[^0-9+]', '', 'g')"
        forms = [normalise(t.role, value)]
    else:
        expr = _comparable(t.column)
        forms = [" ".join(str(value).split()).lower()]
    if key is not None:
        forms.append(str(pseudonym(value, t.role, key)))
    return f"{expr} IN ({', '.join('?' for _ in forms)})", forms


def _relations(con: Any) -> set[tuple[str, str]]:
    rows = con.execute(
        "SELECT table_schema, table_name FROM information_schema.tables WHERE table_type = 'BASE TABLE'"
    ).fetchall()
    return {(str(s), str(t)) for s, t in rows}


def _dbt_pii_nodes(manifest: dict[str, Any], roles: set[str]) -> list[tuple[str, str, str, str]]:
    """(schema, table, column, role) for every materialised dbt node with a PII column."""
    out = []
    for node in (manifest.get("nodes") or {}).values():
        if node.get("resource_type") not in ("model", "snapshot", "seed"):
            continue
        if (node.get("config") or {}).get("materialized") in ("view", "ephemeral"):
            continue
        table = node.get("alias") or node.get("name")
        for cname, col in (node.get("columns") or {}).items():
            role = _column_meta(col).get("role")
            if role in roles:
                out.append((str(node.get("schema")), str(table), str(cname), str(role)))
    return out


def locate(project_dir: str | Path, con: Any, roles_wanted: set[str]) -> Plan:
    """Every warehouse table that can hold a value of these PII roles."""
    d = Path(project_dir)
    pii = _pii_roles()
    present = _relations(con)
    plan = Plan()
    seen: set[tuple[str, str, str]] = set()

    def add(schema: str, table: str, column: str, role: str, kind: str) -> None:
        k = (schema, table, column)
        if k not in seen and (schema, table) in present:
            seen.add(k)
            plan.targets.append(Target(schema, table, column, role, kind))

    for ann in _annotations(d):
        # pii_columns minus raw_allowed would understate: a raw-allowed column
        # still holds the subject. Every PII column is a place to look.
        for col, role in ann.roles.items():
            if role in pii and role in roles_wanted:
                add(ann.source or "raw", _norm_ident(ann.resource), _norm_ident(col), role, "raw")

    manifest = _manifest(d)
    if manifest is None:
        plan.gaps.append(
            f"no {MANIFEST}: derived copies (incremental models, "
            "snapshots) cannot be located — run `pf seed` or `dbt parse`"
        )
    else:
        for schema, table, col, role in _dbt_pii_nodes(manifest, pii):
            if role in roles_wanted:
                add(schema, table, col, role, "derived")
    return plan


def _load_package_files(project: str) -> list[Path]:
    """Completed job files dlt kept for this project's pipelines — row copies."""
    try:
        from dlt.common.pipeline import get_dlt_pipelines_dir

        base = Path(get_dlt_pipelines_dir())
    except Exception:  # noqa: BLE001
        return []
    out: list[Path] = []
    for pdir in base.glob(f"{project}_*"):
        for jobs in pdir.glob("load/loaded/*/completed_jobs"):
            out.extend(p for p in jobs.iterdir() if p.is_file())
    return sorted(out)


def _subject(subject: dict[str, str]) -> dict[str, str]:
    pii = _pii_roles()
    bad = sorted(set(subject) - pii)
    if bad or not subject:
        raise ComplianceError(
            f"subject roles must be PII roles ({', '.join(sorted(pii))}); got {', '.join(bad) or 'none'}"
        )
    return subject


def _key_for(project_dir: Path) -> bytes | None:
    return resolve_key() if load_gdpr(project_dir).pseudonymise == "hmac" else None


def erasure_plan(project_dir: str | Path, warehouse: Any, subject: dict[str, str], project: str = "") -> Plan:
    """Locate and count every copy of one subject. Reads only."""
    import duckdb

    d = Path(project_dir)
    subject = _subject(subject)
    key = _key_for(d)
    con = duckdb.connect(warehouse.dsn, read_only=True)
    try:
        plan = locate(d, con, set(subject))
        for t in plan.targets:
            where, params = _predicate(t, subject[t.role], key)
            t.rows = int(con.execute(f"SELECT count(*) FROM {t.relation} WHERE {where}", params).fetchone()[0])
    finally:
        con.close()
    if project:
        plan.load_files = _load_package_files(project)
    return plan


def apply_erasure(
    project_dir: str | Path, warehouse: Any, subject: dict[str, str], *, request_id: str, group: str, project: str
) -> Plan:
    """Delete every located copy in one transaction, and record that it happened.

    Refuses an incomplete plan: deleting the raw rows while an incremental model
    keeps the subject produces a confident, false "erased".
    """
    import duckdb

    from pf.provenance.ledger import action
    from pf.runtime.quack import write_window

    if not request_id.strip():
        raise ComplianceError(
            "an erasure needs --request-id: the reference of the subject's request, recorded instead of their identity"
        )
    d = Path(project_dir)
    plan = erasure_plan(d, warehouse, subject, project=project)
    if not plan.complete:
        raise ComplianceError("erasure refused, plan incomplete: " + "; ".join(plan.gaps))
    key = _key_for(d)
    root = layout(d) or d
    summary = f"GDPR Art. 17 erasure, request {request_id}"
    with action(
        root, tool="gdpr.erase", target=f"{group}/{project}", summary=summary, group=group, project=project
    ) as rec:
        with write_window(None if warehouse.motherduck else warehouse.path):
            con = duckdb.connect(warehouse.dsn)
            try:
                con.execute("BEGIN")
                for t in plan.targets:
                    where, params = _predicate(t, subject[t.role], key)
                    con.execute(f"DELETE FROM {t.relation} WHERE {where}", params)
                con.execute("COMMIT")
            except Exception:
                con.execute("ROLLBACK")
                raise
            finally:
                con.close()
        for f in plan.load_files:
            f.unlink(missing_ok=True)
        rec["detail"] = {
            "request": request_id,
            "rows": plan.rows,
            "tables": sorted({f"{t.schema}.{t.table}" for t in plan.targets if t.rows}),
            "load_package_files": len(plan.load_files),
        }
    return plan


def export_subject(project_dir: str | Path, warehouse: Any, subject: dict[str, str], out: Path) -> int:
    """Art. 15: every located row, written to `out` (never to a terminal)."""
    import duckdb

    d = Path(project_dir)
    plan = erasure_plan(d, warehouse, subject)
    key = _key_for(d)
    con = duckdb.connect(warehouse.dsn, read_only=True)
    payload: dict[str, list[dict[str, Any]]] = {}
    try:
        for t in plan.targets:
            if not t.rows:
                continue
            where, params = _predicate(t, subject[t.role], key)
            cur = con.execute(f"SELECT * FROM {t.relation} WHERE {where}", params)
            names = [c[0] for c in cur.description]
            payload[f"{t.schema}.{t.table}"] = [dict(zip(names, r, strict=True)) for r in cur.fetchall()]
    finally:
        con.close()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {"generated": datetime.now(UTC).isoformat(), "gaps": plan.gaps, "records": payload},
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    return sum(len(v) for v in payload.values())


# ------------------------------------------------------------- retention --
@dataclass
class Expiry:
    schema: str
    table: str
    column: str
    days: int
    kind: str
    rows: int = 0

    @property
    def relation(self) -> str:
        return f"{_q(self.schema)}.{_q(self.table)}"

    @property
    def where(self) -> str:
        return f"CAST({_q(self.column)} AS TIMESTAMP) < now()::TIMESTAMP - INTERVAL {int(self.days)} DAY"


def retention_plan(project_dir: str | Path, warehouse: Any) -> list[Expiry]:
    """Rows older than their activity's retention, raw and in materialised dbt nodes."""
    import duckdb

    d = Path(project_dir)
    g = load_gdpr(d)
    manifest = _manifest(d) or {}
    con = duckdb.connect(warehouse.dsn, read_only=True)
    out: list[Expiry] = []
    try:
        present = _relations(con)
        for ann in _annotations(d):
            act = g.activity(ann.resource)
            ev = next((c for c, r in ann.roles.items() if r == "event_time"), None)
            if not act or not act.retention_days or ev is None:
                continue
            raw = (ann.source or "raw", _norm_ident(ann.resource))
            items = [Expiry(*raw, _norm_ident(ev), act.retention_days, "raw")]
            staged = _target_name(ev, "event_time", ann.rename)
            src_id = f".{ann.source}.{ann.resource}"
            for node in _descendants(manifest, src_id):
                cols = node.get("columns") or {}
                if staged in cols and (node.get("config") or {}).get("materialized") not in ("view", "ephemeral"):
                    items.append(
                        Expiry(
                            str(node.get("schema")),
                            str(node.get("alias") or node.get("name")),
                            staged,
                            act.retention_days,
                            "derived",
                        )
                    )
            for e in items:
                if (e.schema, e.table) in present:
                    e.rows = int(con.execute(f"SELECT count(*) FROM {e.relation} WHERE {e.where}").fetchone()[0])
                    out.append(e)
    finally:
        con.close()
    return out


def _descendants(manifest: dict[str, Any], source_suffix: str) -> list[dict[str, Any]]:
    nodes = manifest.get("nodes") or {}
    start = {sid for sid in (manifest.get("sources") or {}) if sid.endswith(source_suffix)}
    found: set[str] = set()
    frontier = set(start)
    while frontier:
        nxt = {
            nid
            for nid, n in nodes.items()
            if nid not in found and frontier & set((n.get("depends_on") or {}).get("nodes") or [])
        }
        found |= nxt
        frontier = nxt
    return [nodes[n] for n in sorted(found)]


def apply_retention(project_dir: str | Path, warehouse: Any, *, group: str, project: str) -> list[Expiry]:
    import duckdb

    from pf.provenance.ledger import action
    from pf.runtime.quack import write_window

    d = Path(project_dir)
    plan = retention_plan(d, warehouse)
    due = [e for e in plan if e.rows]
    with action(
        layout(d) or d,
        tool="gdpr.retention",
        target=f"{group}/{project}",
        summary="GDPR Art. 5(1)(e) retention purge",
        group=group,
        project=project,
    ) as rec:
        with write_window(None if warehouse.motherduck else warehouse.path):
            con = duckdb.connect(warehouse.dsn)
            try:
                con.execute("BEGIN")
                for e in due:
                    con.execute(f"DELETE FROM {e.relation} WHERE {e.where}")
                con.execute("COMMIT")
            except Exception:
                con.execute("ROLLBACK")
                raise
            finally:
                con.close()
        rec["detail"] = {"rows": sum(e.rows for e in due), "tables": [f"{e.schema}.{e.table}" for e in due]}
    return plan


# -------------------------------------------------------------- bootstrap --
def bootstrap_project(root: Path, group: str, project: str, project_dir: Path, config: dict[str, Any]) -> Any:
    """Report the declaration's state on every `pf bootstrap`. Never fails it:
    an incomplete record is a finding for its owner, not a broken scaffold."""
    from pf.scaffold.bootstrap import StepResult

    checks = check_project(project_dir)
    bad = [c for c in checks if c.status == "fail"]
    detail = (
        f"{len(bad)} finding(s) — `pf tool gdpr check {group} {project}`" if bad else f"{len(checks)} check(s) pass"
    )
    return StepResult("gdpr", "ok", detail)


# ------------------------------------------------------------- capability --
GDPR_TEMPLATE = """\
# GDPR declaration — {{group}}/{{project}}
#
# Read by the dlt runtime on every run while the `gdpr` tool is enabled in
# tools.yaml (pf.runtime.compliance), and by `pf tool gdpr check|ropa|erase|
# retention`. Seeded once; yours to edit. See docs/gdpr.md.
version: 1

# Art. 30(1)(a): the legal entity, and who answers for it.
controller: ""
dpo: ""

# What happens to every column whose ontology role is pii_* before dlt
# normalises it:
#   hmac  keyed HMAC-SHA256 pseudonym (deterministic: joins and erasure work).
#         Needs `[gdpr] pseudonymisation_key` (>= 32 bytes) in
#         .dlt/secrets.toml or GDPR__PSEUDONYMISATION_KEY; without it the load
#         is refused rather than landing raw PII.
#   drop  remove the column at ingest.
#   none  land raw — `pf tool gdpr check` reports it.
pseudonymise: hmac

# Chapter V. Where the warehouse may sit, and where it does.
residency: [EU, EEA]
destination_region: ""

# One entry per dlt resource that carries a pii_* role (see
# contracts/annotations.yaml). lawful_basis is one of: consent, contract,
# legal_obligation, vital_interests, public_task, legitimate_interests.
activities: {}
#  customers:
#    purpose: Order fulfilment and customer support
#    lawful_basis: contract
#    retention_days: 1095            # needs an event_time column to age by
#    recipients: [payment processor]
#    raw_allowed:                    # column -> why it may land un-pseudonymised
#      country: not identifying on its own
"""

GDPR_DOCS = """\
# GDPR — {{group}}/{{project}}

Enabled by the `gdpr` tool. The declaration is `governance/gdpr.yaml`; the
enforcement is the dlt runtime, so no source file has to remember it.

## On every dlt run

- PII columns (ontology roles `pii_*`) are pseudonymised before normalisation:
  `hmac256:<key id>:<hex>`, keyed from `[gdpr] pseudonymisation_key` in
  `.dlt/secrets.toml`. No key, no load.
- dlt's completed load packages are deleted and the merge staging dataset is
  truncated after the load — both are full copies of the rows otherwise.

## Commands

    pf tool gdpr check {{group}} {{project}}       declaration complete and true?
    pf tool gdpr ropa {{group}} {{project}}        write governance/ropa.md (Art. 30)
    pf tool gdpr erase {{group}} {{project}} --subject pii_email=... --request-id REQ-1
                                                  plan; add --apply to delete (Art. 17)
    pf tool gdpr access {{group}} {{project}} --subject pii_email=... --out PATH
                                                  export the subject's rows (Art. 15)
    pf tool gdpr retention {{group}} {{project}}   expired rows; --apply purges (Art. 5(1)(e))

Erasure deletes from the raw tables *and* every materialised dbt node whose
column meta carries a PII role — incremental models and snapshots keep rows a
raw delete cannot reach. It refuses to run without a dbt manifest, and records
the request id, never the identifier, in the provenance ledger.
"""

CAPABILITY = Capability(
    name="gdpr",
    description="GDPR on dlt: pseudonymisation at ingest, Art. 30 records, "
    "erasure, access and retention over raw and derived copies.",
    files={GDPR_FILE: GDPR_TEMPLATE, "docs/gdpr.md": GDPR_DOCS},
    preserve=(GDPR_FILE,),
    settings={
        "permissions": {
            "allow": [
                # Read-only subcommands only. erase/retention --apply delete rows and
                # stay a prompt every time.
                "Bash(pf tool gdpr check:*)",
                "Bash(pf tool gdpr ropa:*)",
            ]
        }
    },
    gate={"impact_required": [f"**/{GDPR_FILE}"]},
)

TOOL = Tool(
    name="gdpr",
    title="GDPR (dlt)",
    summary="Pseudonymise PII at ingest, keep the Art. 30 record, and erase, "
    "export or expire a subject across raw and derived tables.",
    url="https://eur-lex.europa.eu/eli/reg/2016/679/oj",
    scope=frozenset({"project", "group"}),
    capability=CAPABILITY,
    default_enabled=False,
    # check/ropa read YAML; only erase/access/retention need the warehouse.
    offline=True,
    requires=(Requirement("python", "dlt", "uv sync"), Requirement("python", "duckdb", "uv sync")),
    bootstrap="pf.tools.gdpr:bootstrap_project",
    commands="pf.tools.gdpr:register_commands",
    stack_layer={
        "layer": "governance",
        "title": "GDPR (dlt runtime)",
        "upstream": "dlt",
        "toolkits": ["dlt-ingest"],
        "artefacts": GDPR_FILE,
        "node_kinds": [],
    },
)


# -------------------------------------------------------------------- cli --
def _subject_arg(pairs: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in pairs:
        role, sep, value = p.partition("=")
        if not sep or not value.strip():
            raise ComplianceError(f"--subject takes role=value, e.g. pii_email=a@b.eu; got {p!r}")
        out[role.strip()] = value.strip()
    return out


def register_commands(app: Any) -> None:
    """Attach `pf tool gdpr ...`. Imported lazily by the CLI."""
    import typer
    from rich.console import Console

    console = Console()
    g_app = typer.Typer(help="GDPR on dlt: records, erasure, access, retention.")

    def _ctx(group: str, project: str) -> tuple[Path, Any]:
        from pf.cli import pdir
        from pf.runtime.warehouse import Warehouse

        d = pdir(group, project)
        return d, Warehouse.for_project(d, group, project)

    def _fail(exc: Exception) -> None:
        console.print(f"[red]✗[/] {exc}")
        raise typer.Exit(1)

    @g_app.command("check")
    def cmd_check(group: str, project: str) -> None:
        """Is the declaration complete, and does the code let it be enforced?"""
        d, _ = _ctx(group, project)
        checks = check_project(d)
        for c in checks:
            mark = {"pass": "[green]✓[/]", "fail": "[red]✗[/]"}.get(c.status, "[yellow]?[/]")
            console.print(f"{mark} {c.name}  [dim]{c.evidence}[/]")
        raise typer.Exit(1 if any(c.status == "fail" for c in checks) else 0)

    @g_app.command("ropa")
    def cmd_ropa(group: str, project: str) -> None:
        """Write governance/ropa.md — the Art. 30(1) record of processing."""
        d, _ = _ctx(group, project)
        out = d / ROPA_FILE
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_ropa(d, group, project), encoding="utf-8")
        console.print(f"[green]✓[/] {out}")

    @g_app.command("erase")
    def cmd_erase(
        group: str,
        project: str,
        subject: list[str] = typer.Option(..., "--subject", help="role=value, repeatable"),
        request_id: str = typer.Option("", "--request-id"),
        apply: bool = typer.Option(False, "--apply", help="delete; default is a plan"),
    ) -> None:
        """Locate every copy of one data subject; --apply deletes them (Art. 17)."""
        d, wh = _ctx(group, project)
        try:
            subj = _subject_arg(subject)
            plan = (
                apply_erasure(d, wh, subj, request_id=request_id, group=group, project=project)
                if apply
                else erasure_plan(d, wh, subj, project=project)
            )
        except ComplianceError as exc:
            _fail(exc)
            return
        for t in plan.targets:
            console.print(f"  {t.kind:8} {t.schema}.{t.table}.{t.column}  {t.rows} row(s)")
        for gap in plan.gaps:
            console.print(f"[yellow]![/] {gap}")
        if plan.load_files:
            console.print(f"  dlt load packages: {len(plan.load_files)} job file(s)")
        verb = "deleted" if apply else "would delete"
        console.print(
            f"{'[green]✓[/]' if apply else '[cyan]▸[/]'} {verb} {plan.rows} row(s)"
            + ("" if apply else " — rerun with --apply --request-id <ref>")
        )

    @g_app.command("access")
    def cmd_access(
        group: str,
        project: str,
        subject: list[str] = typer.Option(..., "--subject"),
        out: Path = typer.Option(..., "--out", help="file to write; never stdout"),
    ) -> None:
        """Export every located row for one subject (Art. 15)."""
        d, wh = _ctx(group, project)
        try:
            n = export_subject(d, wh, _subject_arg(subject), out)
        except ComplianceError as exc:
            _fail(exc)
            return
        console.print(f"[green]✓[/] {n} row(s) → {out}")

    @g_app.command("retention")
    def cmd_retention(group: str, project: str, apply: bool = typer.Option(False, "--apply")) -> None:
        """Rows past their declared retention; --apply purges them (Art. 5(1)(e))."""
        d, wh = _ctx(group, project)
        plan = apply_retention(d, wh, group=group, project=project) if apply else retention_plan(d, wh)
        for e in plan:
            console.print(f"  {e.kind:8} {e.schema}.{e.table}  {e.rows} row(s) older than {e.days}d")
        total = sum(e.rows for e in plan)
        console.print(f"{'[green]✓[/] purged' if apply else '[cyan]▸[/] due'} {total} row(s)")

    app.add_typer(g_app, name="gdpr")


__all__ = [
    "CAPABILITY",
    "TOOL",
    "Plan",
    "Target",
    "apply_erasure",
    "apply_retention",
    "check_project",
    "erasure_plan",
    "export_subject",
    "render_ropa",
    "retention_plan",
]
