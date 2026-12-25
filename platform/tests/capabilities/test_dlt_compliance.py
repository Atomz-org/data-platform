"""GDPR and DORA bind inside the dlt run — not in each project's source code."""

from __future__ import annotations

import ast
from pathlib import Path

import dlt
import duckdb
import pytest
import yaml
from conftest import REPO_ROOT
from pf import obs
from pf.ontology import annotate
from pf.runtime import compliance
from pf.runtime.compliance import ComplianceError, Regimes, pseudonym
from pf.runtime.dlt_runtime import run_source
from pf.runtime.warehouse import Warehouse

KEY = "k" * 48


# ---------------------------------------------------------------- fixtures --
def make_project(
    tmp_path: Path, tools: tuple[str, ...] = (), gdpr: dict | None = None, dora: dict | None = None
) -> tuple[Path, Path, Warehouse]:
    root = tmp_path / "repo"
    d = root / "groups" / "g" / "projects" / "p"
    (d / "governance").mkdir(parents=True)
    (root / "platform").mkdir(exist_ok=True)
    (root / "groups" / "g" / "tools.yaml").write_text(
        yaml.safe_dump({"version": 1, "tools": {t: {"enabled": True} for t in tools}})
    )
    if gdpr is not None:
        (d / "governance" / "gdpr.yaml").write_text(yaml.safe_dump(gdpr))
    if dora is not None:
        (d / "governance" / "dora.yaml").write_text(yaml.safe_dump(dora))
    return root, d, Warehouse.for_project(d, "g", "p")


@pytest.fixture(autouse=True)
def dlt_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "dlt"
    monkeypatch.setenv("DLT_DATA_DIR", str(home))
    monkeypatch.delenv(compliance.KEY_ENV, raising=False)
    return home


def customers(name: str, rows: list[dict]):
    @annotate(
        concept="Customer", source="crm", roles={"id": "natural_key", "email": "pii_email", "full_name": "pii_name"}
    )
    @dlt.resource(name=name, primary_key="id", write_disposition="merge")
    def _res():
        yield rows

    return _res


def table(wh: Warehouse, sql: str) -> list[tuple]:
    con = duckdb.connect(str(wh.path), read_only=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


ROWS = [
    {"id": 1, "email": "Jane@Example.EU ", "full_name": "Jane Doe"},
    {"id": 2, "email": "max@example.eu", "full_name": "Max Muster"},
]


# -------------------------------------------------------- pseudonymisation --
def test_pii_is_pseudonymised_before_it_reaches_the_warehouse(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(compliance.KEY_ENV, KEY)
    _, _, wh = make_project(tmp_path, ("gdpr",), gdpr={"pseudonymise": "hmac"})
    info = run_source(wh, customers("cust_a", ROWS), source_name="crm")
    assert info["pseudonymised"] == ["cust_a.email", "cust_a.full_name"]
    got = dict(table(wh, "SELECT id, email FROM crm.cust_a"))
    assert got[1] == pseudonym("jane@example.eu", "pii_email", KEY.encode())
    assert "example" not in " ".join(v for _, v in table(wh, "SELECT id, full_name FROM crm.cust_a"))


def test_rerunning_the_same_resource_object_never_hashes_twice(tmp_path, monkeypatch) -> None:
    """Dagster re-runs an asset over one resource object, and `add_map` mutates
    it — a second digest of a digest would be a subject no erasure can find."""
    monkeypatch.setenv(compliance.KEY_ENV, KEY)
    _, _, wh = make_project(tmp_path, ("gdpr",), gdpr={"pseudonymise": "hmac"})
    res = customers("cust_b", ROWS)
    run_source(wh, res, source_name="crm")
    run_source(wh, res, source_name="crm")
    got = dict(table(wh, "SELECT id, email FROM crm.cust_b"))
    assert got[2] == pseudonym("max@example.eu", "pii_email", KEY.encode())


def test_no_key_refuses_the_load_rather_than_landing_raw_pii(tmp_path) -> None:
    _, _, wh = make_project(tmp_path, ("gdpr",), gdpr={"pseudonymise": "hmac"})
    with pytest.raises(ComplianceError, match="no key"):
        run_source(wh, customers("cust_c", ROWS), source_name="crm")
    assert not wh.path.exists() or not table(wh, "SELECT 1 FROM information_schema.tables WHERE table_name = 'cust_c'")


def test_a_short_key_is_refused(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(compliance.KEY_ENV, "short")
    _, _, wh = make_project(tmp_path, ("gdpr",), gdpr={"pseudonymise": "hmac"})
    with pytest.raises(ComplianceError, match="at least 32"):
        run_source(wh, customers("cust_d", ROWS), source_name="crm")


def test_raw_allowed_needs_a_reason(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(compliance.KEY_ENV, KEY)
    _, _, wh = make_project(
        tmp_path,
        ("gdpr",),
        gdpr={
            "pseudonymise": "hmac",
            "activities": {"cust_e": {"raw_allowed": {"full_name": "printed on the parcel label", "email": ""}}},
        },
    )
    run_source(wh, customers("cust_e", ROWS), source_name="crm")
    email, name = table(wh, "SELECT email, full_name FROM crm.cust_e WHERE id = 1")[0]
    assert name == "Jane Doe"  # a reason was given
    assert compliance.is_pseudonym(email)  # an empty reason is not one


def test_drop_mode_removes_the_column(tmp_path) -> None:
    _, _, wh = make_project(tmp_path, ("gdpr",), gdpr={"pseudonymise": "drop"})
    run_source(wh, customers("cust_f", ROWS), source_name="crm")
    cols = {c for (c,) in table(wh, "SELECT column_name FROM information_schema.columns WHERE table_name = 'cust_f'")}
    assert "email" not in cols and "full_name" not in cols and "id" in cols


def test_arrow_items_are_pseudonymised_too() -> None:
    import pyarrow as pa

    step = compliance.Pseudonymiser({"email": "pii_email"}, "hmac", KEY.encode())
    out = step(pa.table({"id": [1], "email": ["A@b.eu"]}))
    assert out.column("email").to_pylist() == [pseudonym("a@b.eu", "pii_email", KEY.encode())]


def test_source_keys_match_annotations_written_against_warehouse_names() -> None:
    """dlt snake-cases `emailAddress` to `email_address`; the annotation names
    the warehouse column, the row carries the source key."""
    step = compliance.Pseudonymiser({"email_address": "pii_email"}, "hmac", KEY.encode())
    assert compliance.is_pseudonym(step({"emailAddress": "a@b.eu"})["emailAddress"])


def test_a_project_without_the_tools_runs_exactly_as_before(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(compliance.KEY_ENV, KEY)
    # gdpr.yaml present but the tool not enabled: the file decides nothing.
    _, _, wh = make_project(tmp_path, (), gdpr={"pseudonymise": "hmac"})
    info = run_source(wh, customers("cust_g", ROWS), source_name="crm")
    assert "pseudonymised" not in info
    assert table(wh, "SELECT email FROM crm.cust_g WHERE id = 2") == [("max@example.eu",)]


# ------------------------------------------------------------- dlt copies --
def _completed_jobs(home: Path, pipeline: str) -> list[Path]:
    return [p for p in (home / "pipelines" / pipeline).glob("load/loaded/*/completed_jobs/*") if p.is_file()]


def test_gdpr_clears_the_load_packages_dlt_keeps(tmp_path, monkeypatch, dlt_home) -> None:
    monkeypatch.setenv(compliance.KEY_ENV, KEY)
    _, _, wh = make_project(tmp_path, ("gdpr",), gdpr={"pseudonymise": "hmac"})
    run_source(wh, customers("cust_h", ROWS), source_name="crm")
    assert _completed_jobs(dlt_home, "p_crm") == []


def test_without_gdpr_dlt_keeps_the_rows_on_disk(tmp_path, dlt_home) -> None:
    """The control for the test above: this is the copy GDPR mode removes."""
    _, _, wh = make_project(tmp_path, ())
    run_source(wh, customers("cust_i", ROWS), source_name="crm")
    assert _completed_jobs(dlt_home, "p_crm")


def test_settings_are_scoped_to_the_run(monkeypatch) -> None:
    monkeypatch.setenv("LOAD__RAISE_ON_FAILED_JOBS", "false")
    reg = Regimes(dora=compliance.Dora(request_max_attempts=9))
    with compliance.dlt_environment(reg) as env:
        import os

        assert os.environ["RUNTIME__REQUEST_MAX_ATTEMPTS"] == "9"
        assert os.environ["LOAD__RAISE_ON_FAILED_JOBS"] == "true"
    assert os.environ["LOAD__RAISE_ON_FAILED_JOBS"] == "false"
    assert "RUNTIME__REQUEST_MAX_ATTEMPTS" not in os.environ and env


# ------------------------------------------------------------- DORA runs --
def test_dora_records_every_run(tmp_path) -> None:
    root, _, wh = make_project(tmp_path, ("dora",), dora={})
    run_source(wh, customers("cust_j", ROWS), source_name="crm")

    @annotate(concept="Customer", source="crm", roles={"id": "natural_key"})
    @dlt.resource(name="cust_broken")
    def broken():
        raise RuntimeError("upstream 503 for jane@example.eu")
        yield  # pragma: no cover

    with pytest.raises(Exception):  # noqa: B017 — dlt wraps it; any failure will do
        run_source(wh, broken, source_name="crm")
    runs = obs.query("SELECT status, message FROM pipeline_runs ORDER BY ts", root=root)
    assert [r["status"] for r in runs] == ["ok", "failed"]
    assert runs[1]["message"].startswith("PipelineStepFailed")


def test_under_gdpr_a_failure_message_never_quotes_data(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(compliance.KEY_ENV, KEY)
    root, _, wh = make_project(tmp_path, ("dora", "gdpr"), dora={}, gdpr={})

    @annotate(concept="Customer", source="crm", roles={"id": "natural_key"})
    @dlt.resource(name="cust_broken2")
    def broken():
        raise RuntimeError("refused row jane@example.eu")
        yield  # pragma: no cover

    with pytest.raises(Exception):  # noqa: B017
        run_source(wh, broken, source_name="crm")
    [run] = obs.query("SELECT message FROM pipeline_runs", root=root)
    assert "jane" not in run["message"] and run["message"]


def test_a_load_refused_before_extraction_is_recorded_as_a_failed_run(tmp_path) -> None:
    """No key refuses the load before a row moves — and under DORA that is
    still an outage of the feed, so it lands in `pipeline_runs` like any
    failure (as the exception type only, because GDPR is on)."""
    root, _, wh = make_project(tmp_path, ("dora", "gdpr"), dora={}, gdpr={"pseudonymise": "hmac"})
    with pytest.raises(ComplianceError, match="no key"):
        run_source(wh, customers("cust_k", ROWS), source_name="crm")
    [run] = obs.query("SELECT name, status, message FROM pipeline_runs", root=root)
    assert (run["name"], run["status"], run["message"]) == ("p_crm", "failed", "ComplianceError")


# ---------------------------------------------------------- upstream drift --
#: SECTION__KEY -> (installed config spec, the vendored file that declares it).
SPECS = {
    "RUNTIME": (
        "dlt.common.configuration.specs:RuntimeConfiguration",
        "dlt/common/configuration/specs/runtime_configuration.py",
    ),
    "LOAD": ("dlt.load.configuration:LoaderConfiguration", "dlt/load/configuration.py"),
}
STORAGE = ("dlt.common.storages:LoadStorageConfiguration", "dlt/common/storages/configuration.py")


def _settings() -> dict[str, str]:
    return compliance.dlt_settings(Regimes(gdpr=compliance.Gdpr(), dora=compliance.Dora()))


def _spec(key: str) -> tuple[str, str]:
    section, _, name = key.partition("__")
    return STORAGE if name == "DELETE_COMPLETED_JOBS" else SPECS[section]


def test_dlt_config_keys_exist() -> None:
    """An env var dlt does not read is an obligation silently switched off."""
    import importlib

    for key in _settings():
        mod, _, cls = _spec(key)[0].partition(":")
        spec = getattr(importlib.import_module(mod), cls)
        assert key.partition("__")[2].lower() in spec.__annotations__ or hasattr(
            spec, key.partition("__")[2].lower()
        ), key


def test_dlt_config_keys_exist_in_the_vendored_upstream() -> None:
    """The same claim against `vendor/dlt`, so a vendor sync that renames one
    fails here before the upgrade reaches `uv.lock`."""
    base = REPO_ROOT / "vendor" / "dlt"
    if not (base / "dlt").is_dir():
        pytest.skip("vendor/dlt not checked out")
    for key in _settings():
        path = base / _spec(key)[1]
        fields = {
            t.target.id
            for n in ast.walk(ast.parse(path.read_text()))
            if isinstance(n, ast.ClassDef)
            for t in n.body
            if isinstance(t, ast.AnnAssign) and isinstance(t.target, ast.Name)
        }
        assert key.partition("__")[2].lower() in fields, (key, path)
