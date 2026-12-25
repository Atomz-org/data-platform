"""`pf tool gdpr`: the record, and erasure that reaches every copy."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import dlt
import duckdb
import pytest
import yaml
from pf.ontology import annotate
from pf.runtime import compliance
from pf.runtime.compliance import ComplianceError, pseudonym
from pf.runtime.dlt_runtime import run_source
from pf.runtime.warehouse import Warehouse
from pf.tools import gdpr as tool

KEY = "k" * 48
ACTIVITY = {"purpose": "Order fulfilment", "lawful_basis": "contract", "retention_days": 30}


@pytest.fixture(autouse=True)
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DLT_DATA_DIR", str(tmp_path / "dlt"))
    monkeypatch.setenv(compliance.KEY_ENV, KEY)


def project(tmp_path: Path, name: str, gdpr: dict | None = None) -> tuple[Path, Path, Warehouse]:
    root = tmp_path / "repo"
    d = root / "groups" / "g" / "projects" / "p"
    (d / "governance").mkdir(parents=True)
    (d / "contracts").mkdir()
    (root / "platform").mkdir()
    (root / "groups" / "g" / "tools.yaml").write_text(yaml.safe_dump({"tools": {"gdpr": {"enabled": True}}}))
    (d / "governance" / "gdpr.yaml").write_text(
        yaml.safe_dump(
            gdpr
            or {
                "controller": "Acme EU GmbH",
                "pseudonymise": "hmac",
                "destination_region": "EU",
                "activities": {name: ACTIVITY},
            }
        )
    )
    roles = {"id": "natural_key", "email": "pii_email", "created_at": "event_time"}
    (d / "contracts" / "annotations.yaml").write_text(
        yaml.safe_dump({"resources": [{"resource": name, "concept": "Customer", "source": "crm", "roles": roles}]})
    )
    return root, d, Warehouse.for_project(d, "g", "p")


def load(wh: Warehouse, name: str, rows: list[dict]) -> None:
    @annotate(
        concept="Customer", source="crm", roles={"id": "natural_key", "email": "pii_email", "created_at": "event_time"}
    )
    @dlt.resource(name=name, primary_key="id", write_disposition="merge")
    def res():
        yield rows

    run_source(wh, res, source_name="crm")


def sql(wh: Warehouse, q: str) -> list[tuple]:
    con = duckdb.connect(str(wh.path))
    try:
        return con.execute(q).fetchall()
    finally:
        con.close()


def manifest(d: Path, nodes: dict) -> None:
    p = d / "transform" / "target" / "manifest.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"nodes": nodes, "sources": {"source.p.crm.cust": {"resource_type": "source"}}}))


NOW = datetime.now(UTC)
ROWS = [
    {"id": 1, "email": "Jane@Example.eu", "created_at": NOW},
    {"id": 2, "email": "max@example.eu", "created_at": NOW - timedelta(days=90)},
]


# ----------------------------------------------------------------- check --
def test_a_complete_declaration_passes(tmp_path) -> None:
    _, d, _ = project(tmp_path, "cust")
    assert [c for c in tool.check_project(d) if c.status == "fail"] == []


def test_pii_without_a_record_is_a_finding(tmp_path) -> None:
    _, d, _ = project(tmp_path, "cust", gdpr={"pseudonymise": "none", "residency": ["EU"], "destination_region": "US"})
    failed = {c.name for c in tool.check_project(d) if c.status == "fail"}
    assert {"gdpr:controller", "gdpr:pseudonymise", "gdpr:residency", "gdpr:record:cust"} <= failed


def test_a_bad_lawful_basis_names_the_valid_ones(tmp_path) -> None:
    _, d, _ = project(
        tmp_path,
        "cust",
        gdpr={
            "controller": "x",
            "destination_region": "EU",
            "activities": {"cust": {**ACTIVITY, "lawful_basis": "because"}},
        },
    )
    [c] = [c for c in tool.check_project(d) if c.name == "gdpr:record:cust"]
    assert c.status == "fail" and "legitimate_interests" in c.evidence


def test_ropa_is_generated_from_declaration_and_annotations(tmp_path) -> None:
    _, d, _ = project(tmp_path, "cust")
    text = tool.render_ropa(d, "g", "p")
    assert "Acme EU GmbH" in text and "| `crm.cust` | Customer | email address |" in text
    assert "contract" in text and "30 days" in text


# --------------------------------------------------------------- erasure --
DERIVED = {
    "model.p.dim_customer": {
        "resource_type": "model",
        "schema": "marts",
        "name": "dim_customer",
        "config": {"materialized": "incremental"},
        "columns": {"email": {"meta": {"role": "pii_email"}}},
        "depends_on": {"nodes": ["source.p.crm.cust"]},
    }
}


def with_derived_copy(wh: Warehouse) -> None:
    sql(wh, "CREATE SCHEMA marts; CREATE TABLE marts.dim_customer AS SELECT id AS customer_id, email FROM crm.cust")


def test_erasure_reaches_the_raw_table_and_the_incremental_copy(tmp_path) -> None:
    root, d, wh = project(tmp_path, "cust")
    load(wh, "cust", ROWS)
    with_derived_copy(wh)
    manifest(d, DERIVED)

    plan = tool.erasure_plan(d, wh, {"pii_email": " jane@EXAMPLE.eu"})
    assert {(t.kind, t.table, t.rows) for t in plan.targets} == {("raw", "cust", 1), ("derived", "dim_customer", 1)}

    tool.apply_erasure(d, wh, {"pii_email": "jane@example.eu"}, request_id="REQ-7", group="g", project="p")
    assert sql(wh, "SELECT id FROM crm.cust") == [(2,)]
    assert sql(wh, "SELECT customer_id FROM marts.dim_customer") == [(2,)]
    # Accountability without a new copy: the ledger names the request only.
    ledger = "".join(p.read_text() for p in (root / "provenance").rglob("*") if p.is_file())
    assert "REQ-7" in ledger and "jane" not in ledger.lower()
    assert pseudonym("jane@example.eu", "pii_email", KEY.encode()) not in ledger


def test_erasure_finds_rows_loaded_before_pseudonymisation(tmp_path) -> None:
    _, d, wh = project(tmp_path, "cust")
    load(wh, "cust", ROWS)
    sql(
        wh,
        "INSERT INTO crm.cust (id, email, created_at, _dlt_load_id, _dlt_id) "
        "VALUES (3, 'jane@example.eu', now(), 'x', 'y')",
    )
    manifest(d, {})
    plan = tool.erasure_plan(d, wh, {"pii_email": "jane@example.eu"})
    assert plan.rows == 2


def test_erasure_without_a_manifest_is_refused(tmp_path) -> None:
    """A raw delete while an incremental model keeps the subject is a false 'erased'."""
    _, d, wh = project(tmp_path, "cust")
    load(wh, "cust", ROWS)
    with pytest.raises(ComplianceError, match="incomplete"):
        tool.apply_erasure(d, wh, {"pii_email": "jane@example.eu"}, request_id="R", group="g", project="p")
    assert len(sql(wh, "SELECT id FROM crm.cust")) == 2


def test_erasure_needs_a_request_reference(tmp_path) -> None:
    _, d, wh = project(tmp_path, "cust")
    with pytest.raises(ComplianceError, match="request-id"):
        tool.apply_erasure(d, wh, {"pii_email": "a@b.eu"}, request_id=" ", group="g", project="p")


def test_a_subject_must_be_named_by_a_pii_role(tmp_path) -> None:
    _, d, wh = project(tmp_path, "cust")
    load(wh, "cust", ROWS)
    with pytest.raises(ComplianceError, match="PII roles"):
        tool.erasure_plan(d, wh, {"natural_key": "1"})


def test_access_export_goes_to_a_file(tmp_path) -> None:
    _, d, wh = project(tmp_path, "cust")
    load(wh, "cust", ROWS)
    manifest(d, {})
    out = tmp_path / "export" / "subject.json"
    assert tool.export_subject(d, wh, {"pii_email": "jane@example.eu"}, out) == 1
    assert list(json.loads(out.read_text())["records"]) == ["crm.cust"]


# ------------------------------------------------------------- retention --
def test_retention_purges_raw_and_derived_rows_past_their_period(tmp_path) -> None:
    _, d, wh = project(tmp_path, "cust")
    load(wh, "cust", ROWS)
    sql(wh, "CREATE SCHEMA marts; CREATE TABLE marts.fct_signup AS SELECT id, created_at FROM crm.cust")
    manifest(
        d,
        {
            "model.p.fct_signup": {
                "resource_type": "model",
                "schema": "marts",
                "name": "fct_signup",
                "config": {"materialized": "table"},
                "columns": {"created_at": {}},
                "depends_on": {"nodes": ["source.p.crm.cust"]},
            }
        },
    )
    due = {(e.kind, e.table): e.rows for e in tool.retention_plan(d, wh)}
    assert due == {("raw", "cust"): 1, ("derived", "fct_signup"): 1}
    tool.apply_retention(d, wh, group="g", project="p")
    assert sql(wh, "SELECT id FROM crm.cust") == [(1,)]
    assert sql(wh, "SELECT id FROM marts.fct_signup") == [(1,)]


def test_retention_without_an_event_time_is_a_finding(tmp_path) -> None:
    _, d, _ = project(tmp_path, "cust")
    (d / "contracts" / "annotations.yaml").write_text(
        yaml.safe_dump(
            {
                "resources": [
                    {"resource": "cust", "concept": "Customer", "source": "crm", "roles": {"email": "pii_email"}}
                ]
            }
        )
    )
    [c] = [c for c in tool.check_project(d) if c.name == "gdpr:retention:cust"]
    assert c.status == "fail"


def test_the_tool_is_opt_in_and_only_tightens_the_gate() -> None:
    assert tool.TOOL.default_enabled is False
    assert set(tool.TOOL.gate_sections()) <= {"impact_required"}
    allowed = tool.CAPABILITY.settings["permissions"]["allow"]
    assert not any("erase" in a or "retention" in a for a in allowed)
