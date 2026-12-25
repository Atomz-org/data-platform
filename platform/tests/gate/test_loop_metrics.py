"""`pf loop metrics`: what each loop did for what it cost, from the ledger.

The properties pinned are the ones that would make the dashboard lie: a row
that is not a run of the body (paused, refused by the breaker, a person's
accept/revert/reset) must not count as one; "clean" and "failed" are the
ladder's own sets; a proposal nobody judged is pending, not success; and the
return on spend is undefined until something was accepted, not infinite.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pf import cli
from pf.loops import metrics
from pf.loops.levels import CLEAN, DIRTY
from typer.testing import CliRunner

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)


def _row(
    outcome: str,
    *,
    loop: str = "freshness-triage",
    days_ago: float = 1,
    tokens: int = 0,
    findings: int = 0,
    proposals: int = 0,
    project: str = "p1",
    message: str = "",
    group: str = "acme",
) -> dict:
    return {
        "run_id": "x",
        "loop": loop,
        "group": group,
        "project": project,
        "started_at": (NOW - timedelta(days=days_ago)).isoformat(timespec="seconds"),
        "outcome": outcome,
        "findings": ["f"] * findings,
        "tokens_used": tokens,
        "duration_ms": 10,
        "proposals": [{"status": "recorded"}] * proposals,
        "message": message,
    }


def test_only_runs_of_the_body_are_executions() -> None:
    m = metrics.fold(
        [
            _row("ok", tokens=100, findings=2),
            _row("noop"),
            _row("error"),
            _row("proposed", tokens=300, proposals=1),
            _row("paused"),
            _row("circuit_open"),
            _row("noop", message="manual reset: fixed the feed"),
            _row("accepted"),
            _row("reverted"),
        ]
    )["freshness-triage"]
    assert (m.executions, m.clean, m.pending, m.failed) == (4, 2, 1, 1)
    assert (m.paused, m.refused, m.resets, m.accepted, m.reverted) == (1, 1, 1, 1, 1)
    assert (m.findings, m.proposals, m.tokens) == (2, 1, 400)
    assert m.success_rate == pytest.approx(3 / 4)
    assert m.tokens_per_run == pytest.approx(100)
    assert m.tokens_per_accepted == pytest.approx(400)


def test_clean_and_failed_are_the_ladders_sets() -> None:
    executions = sorted((CLEAN | DIRTY) - metrics.BOOKKEEPING)
    folded = metrics.fold([_row(o) for o in executions])["freshness-triage"]
    assert folded.clean == len(CLEAN - metrics.BOOKKEEPING)
    assert folded.failed == len(DIRTY - metrics.BOOKKEEPING)


def test_no_accepted_proposal_means_no_return_yet() -> None:
    m = metrics.fold([_row("ok", tokens=5_000)])["freshness-triage"]
    assert m.tokens_per_accepted is None
    assert metrics.fold([_row("paused")])["freshness-triage"].success_rate is None


def test_the_window_and_prices_apply() -> None:
    rows = [_row("ok", tokens=1_000, days_ago=2), _row("ok", tokens=9_999, days_ago=40)]
    m = metrics.fold(rows, since=NOW - timedelta(days=30), prices={"freshness-triage": 2e-6})
    assert (m["freshness-triage"].executions, m["freshness-triage"].tokens) == (1, 1_000)
    assert m["freshness-triage"].usd == pytest.approx(0.002)


def test_every_priced_loop_is_one_that_calls_a_model() -> None:
    from pf.loops.registry import all_specs

    priced = metrics.loop_prices()
    assert priced and all(all_specs()[n].agents for n in priced)
    assert "pii-audit" not in priced


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    (tmp_path / "platform").mkdir()
    (tmp_path / "groups" / "acme" / "projects" / "p1").mkdir(parents=True)
    (tmp_path / "groups" / "globex" / "projects" / "g1").mkdir(parents=True)
    now = datetime.now(UTC)
    for group, rows in (
        ("acme", [_row("ok", tokens=10), _row("ok", project="p2", tokens=20)]),
        ("globex", [_row("error", group="globex", project="g1", loop="pii-audit")]),
    ):
        for r in rows:
            r["started_at"] = (now - timedelta(days=1)).isoformat(timespec="seconds")
        (tmp_path / "groups" / group / "loop-ledger.json").write_text(json.dumps(rows))
    return tmp_path


def test_collect_scopes_to_a_family_and_a_project(root: Path) -> None:
    assert set(metrics.collect(root)) == {"freshness-triage", "pii-audit"}
    assert set(metrics.collect(root, group="globex")) == {"pii-audit"}
    assert metrics.collect(root, group="acme", project="p2")["freshness-triage"].tokens == 20


def test_cli_prints_a_table_and_json(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(root)
    res = CliRunner().invoke(cli.app, ["loop", "metrics", "--json", "--group", "acme"])
    assert res.exit_code == 0, res.output
    assert json.loads(res.output)["freshness-triage"]["executions"] == 2
    res = CliRunner().invoke(cli.app, ["loop", "metrics"])
    assert res.exit_code == 0 and "loop metrics · every family" in res.output
    res = CliRunner().invoke(cli.app, ["loop", "metrics", "--days", "1", "--group", "nobody"])
    assert res.exit_code == 0 and "no ledger rows" in res.output


def test_the_mcp_tool_reports_drift_cost_and_runs_for_the_active_project(
        root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from pf.mcp import server

    (root / "groups" / "acme" / "ontology").mkdir()
    (root / "groups" / "acme" / "group.yaml").write_text(
        "group: acme\nlifecycle: active\nbudget:\n  daily_tokens: 1000\n")
    monkeypatch.setenv("PF_PROJECT_DIR", str(root / "groups" / "acme" / "projects" / "p1"))
    assert "loop_health" in server.TOOLS

    out = server.loop_health()
    lines = out.splitlines()
    assert lines[0].startswith("drift: ")  # no LOOP.md here: errors, reported not raised
    assert any(line.startswith("cost: ") and "breaker opens" in line for line in lines)
    assert any(line.startswith("  freshness-triage: 1 run(s)") for line in lines)
