"""`pf tool dora`: the register, derived incidents, and a restore that is proven."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import dlt
import pytest
import yaml
from pf import obs
from pf.ontology import annotate
from pf.runtime.dlt_runtime import run_source
from pf.runtime.warehouse import Warehouse
from pf.tools import dora as tool

PROVIDER = {
    "provider": "Stripe Payments Europe Ltd",
    "service": "payments API",
    "criticality": "important",
    "data_location": "IE",
    "exit_strategy": "replay from settlement files",
}


@pytest.fixture(autouse=True)
def dlt_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DLT_DATA_DIR", str(tmp_path / "dlt"))


def project(tmp_path: Path, dora: dict | None = None) -> tuple[Path, Path, Warehouse]:
    root = tmp_path / "repo"
    d = root / "groups" / "g" / "projects" / "p"
    (d / "governance").mkdir(parents=True)
    (d / "contracts").mkdir()
    (root / "platform").mkdir()
    (root / "groups" / "g" / "tools.yaml").write_text(yaml.safe_dump({"tools": {"dora": {"enabled": True}}}))
    (d / "governance" / "dora.yaml").write_text(
        yaml.safe_dump(
            dora if dora is not None else {"entity": "529900T8BM49AURSDO55", "providers": {"stripe": PROVIDER}}
        )
    )
    (d / "contracts" / "annotations.yaml").write_text(
        yaml.safe_dump(
            {
                "resources": [
                    {"resource": "charges", "concept": "Payment", "source": "stripe", "roles": {"id": "natural_key"}}
                ]
            }
        )
    )
    return root, d, Warehouse.for_project(d, "g", "p")


def runs(root: Path, *rows: tuple[datetime, str]) -> None:
    with obs.connect(root) as con:
        for ts, status in rows:
            con.execute(
                "INSERT INTO pipeline_runs VALUES (?,?,?,?,?,?,?,?,?,?)",
                [str(uuid.uuid4()), ts, "g", "p", "dlt", "p_stripe", status, 0, 0, ""],
            )


# ----------------------------------------------------------------- check --
def test_a_complete_register_passes_except_the_drill(tmp_path) -> None:
    _, d, _ = project(tmp_path)
    by = {c.name: c.status for c in tool.check_project(d, "g", "p")}
    assert by["dora:provider:stripe"] == "pass" and by["dora:entity"] == "pass"
    assert by["dora:drill"] == "unexercised"
    assert "fail" not in by.values()


def test_an_unregistered_source_and_a_stale_row_both_fail(tmp_path) -> None:
    _, d, _ = project(tmp_path, {"providers": {"gone": PROVIDER}})
    failed = {c.name for c in tool.check_project(d, "g", "p") if c.status == "fail"}
    assert {"dora:entity", "dora:provider:stripe", "dora:provider:gone"} <= failed


def test_an_important_function_needs_an_exit_strategy(tmp_path) -> None:
    _, d, _ = project(tmp_path, {"entity": "x", "providers": {"stripe": {**PROVIDER, "exit_strategy": ""}}})
    [c] = [c for c in tool.check_project(d, "g", "p") if c.name == "dora:provider:stripe"]
    assert c.status == "fail" and "exit_strategy" in c.evidence


def test_the_register_lists_every_source_and_the_warehouse(tmp_path) -> None:
    _, d, wh = project(tmp_path)
    rows = tool.register_rows(d, wh)
    assert [r["source"] for r in rows] == ["stripe", "(destination)"]
    assert "529900T8BM49AURSDO55" in tool.render_register(d, "g", "p", wh)
    assert tool.register_csv(d, wh).splitlines()[0].startswith("source,provider")


# ------------------------------------------------------------- incidents --
def test_incidents_are_derived_from_failure_streaks(tmp_path) -> None:
    root, d, _ = project(tmp_path)
    t = datetime(2026, 12, 1, 8, tzinfo=UTC)
    runs(
        root,
        (t, "ok"),
        (t + timedelta(minutes=10), "failed"),
        (t + timedelta(minutes=40), "failed"),
        (t + timedelta(minutes=200), "ok"),
        (t + timedelta(hours=5), "failed"),
        (t + timedelta(hours=5, minutes=20), "ok"),
    )
    [major, minor] = tool.classify_incidents(d, "g", "p")
    assert (major.classification, major.failures, major.minutes) == ("major-candidate", 2, 190.0)
    assert (minor.classification, minor.minutes) == ("minor", 20.0)


def test_the_check_reports_incidents_without_claiming_they_were_notified(tmp_path) -> None:
    """`dora:incidents` evidences Art. 17 (recorded and classified); it stays a
    pass with a major-candidate open, because a run history cannot know
    whether the Art. 19 notification went out — and says so in the detail."""
    root, d, _ = project(tmp_path)
    by = {c.name: c for c in tool.check_project(d, "g", "p")}
    assert by["dora:incidents"].status == "unexercised", "no run recorded is a gap, not a pass"

    t = datetime(2026, 12, 1, 8, tzinfo=UTC)
    runs(root, (t, "ok"), (t + timedelta(minutes=10), "failed"), (t + timedelta(minutes=200), "ok"))
    inc = {c.name: c for c in tool.check_project(d, "g", "p")}["dora:incidents"]
    assert inc.status == "pass"
    assert "3 run(s) recorded" in inc.evidence and "1 major-candidate" in inc.evidence
    assert "Art. 19" in inc.evidence


def test_an_open_streak_is_measured_to_now(tmp_path) -> None:
    root, d, _ = project(tmp_path)
    t = datetime(2026, 12, 1, 8, tzinfo=UTC)
    runs(root, (t, "failed"))
    [i] = tool.classify_incidents(d, "g", "p", now=t + timedelta(minutes=30))
    assert (i.classification, i.ended, i.minutes) == ("open", None, 30.0)


def test_an_unassessed_source_is_never_called_major(tmp_path) -> None:
    root, d, _ = project(tmp_path, {"providers": {}})
    t = datetime(2026, 12, 1, 8, tzinfo=UTC)
    runs(root, (t, "failed"), (t + timedelta(days=1), "ok"))
    [i] = tool.classify_incidents(d, "g", "p")
    assert (i.criticality, i.classification) == ("unassessed", "minor")


# ----------------------------------------------------------------- drill --
def test_a_restore_drill_recovers_state_from_the_destination(tmp_path) -> None:
    _, d, wh = project(tmp_path)

    @annotate(concept="Payment", source="stripe", roles={"id": "natural_key"})
    @dlt.resource(name="charges", primary_key="id", write_disposition="merge")
    def charges():
        yield [{"id": "ch_1", "amount": 10}]

    run_source(wh, charges, source_name="stripe")
    [drill] = tool.restore_drill(d, wh, "g", "p")
    assert drill.restored, drill.detail
    assert drill.tables >= 1 and drill.pipeline == "p_stripe"
    assert not (d / tool.DRILL_DIR).exists()
    by = {c.name: c.status for c in tool.check_project(d, "g", "p")}
    assert by["dora:drill"] == "pass"


def test_a_drill_against_an_empty_destination_fails(tmp_path) -> None:
    _, d, wh = project(tmp_path)
    [drill] = tool.restore_drill(d, wh, "g", "p", record=False)
    assert not drill.restored
