"""`pf loop sync`: every document that restates the loop registry agrees with it.

LOOP.md and loop-budget.md each ran for weeks without rows for two registry
loops, and STATE.md sat untouched for three months while reading like a quiet
platform. The properties pinned here are the ones those failures broke: a loop
the registry runs has a row in both documents, every row says what the code
says, a tool's row is unverified rather than wrong when the tool is absent,
and a spine nobody writes any more is reported instead of trusted.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from conftest import REPO_ROOT
from pf import cli
from pf.agents.base import AGENTS
from pf.agents.models import spec as model_spec
from pf.loops import sync
from pf.loops.registry import SPECS, all_specs
from pf.loops.runner import DEFAULT_DAILY_BUDGET, LoopSpec
from typer.testing import CliRunner

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)


# ------------------------------------------------------------- fixtures --
def _catalogue(specs: dict[str, LoopSpec], drop: str = "", extra: str = "") -> str:
    rows = [
        f"| `{n}` | {'registry' if n in SPECS else '`some` tool'} | {s.cadence} | {s.autonomy} "
        f"| {s.token_budget:,} | {'yes' if s.writes else 'no'} | subject |"
        for n, s in specs.items()
        if n != drop
    ]
    return "\n".join(
        [
            "# LOOP.md",
            "",
            "## Loops",
            "",
            "| Loop | Owner | Cadence | Born | Budget/run | Writes | Subject |",
            "|---|---|---|---|---:|---|---|",
            *rows,
            *([extra] if extra else []),
            "",
            f"Daily budget across all loops: **{DEFAULT_DAILY_BUDGET:,} tokens**.",
            "",
        ]
    )


def _budget(specs: dict[str, LoopSpec], drop: str = "") -> str:
    rows = []
    for n, s in specs.items():
        if n == drop:
            continue
        if s.agents:
            cfg = AGENTS[s.agents[0]]
            effort = cfg.effort if model_spec(cfg.model).supports_effort else "n/a"
            rows.append(f"| `{n}` | {s.token_budget:,} | {cfg.model.removeprefix('claude-')} | {effort} | 5m | why |")
        else:
            rows.append(f"| `{n}` | 0 | — | — | — | why |")
    return "\n".join(
        [
            "# Loop Budget",
            "",
            f"Daily ceiling across all loops: **{DEFAULT_DAILY_BUDGET:,} tokens**.",
            "",
            "| Loop | Budget/run | Model | Effort | Cache | Rationale |",
            "|---|---:|---|---|---|---|",
            *rows,
            "",
        ]
    )


def _state(last_run: datetime, sections: str = "", watch: str = "- (empty)") -> str:
    # Joined, not dedented: an interpolated multi-line section has no indent of
    # its own, so `textwrap.dedent` would strip nothing and indent every heading.
    return "\n".join([
        "# Loop State — data platform", "",
        f"Last run: {last_run.isoformat(timespec='seconds')}", "",
        "## High priority (a loop is acting, or waiting on a human)", "",
        sections or "- (nothing outstanding)", "",
        "## Watch list", "",
        watch, "",
        "---", "footer", "",
    ])


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    specs = all_specs()
    (tmp_path / "LOOP.md").write_text(_catalogue(specs))
    (tmp_path / "loop-budget.md").write_text(_budget(specs))
    (tmp_path / "STATE.md").write_text(_state(NOW - timedelta(hours=3)))
    (tmp_path / "groups" / "acme" / "projects" / "acme-us").mkdir(parents=True)
    (tmp_path / "platform").mkdir()
    return tmp_path


def _kinds(report: sync.Report) -> set[tuple[str, str, str]]:
    return {(i.where, i.loop, i.kind) for i in report.issues}


# ------------------------------------------------------------ the repo --
def test_the_repository_documents_agree_with_the_registry() -> None:
    # The check CI runs. Before LOOP.md and loop-budget.md carried rows for
    # `observability-triage` and `expectations-refresher`, this failed on four.
    report = sync.check(REPO_ROOT, now=NOW)
    assert report.errors == [], "\n".join(i.line() for i in report.errors)


def test_every_loop_that_spends_tokens_names_a_routed_agent() -> None:
    assert sync.registry_issues(all_specs()) == []
    assert all(a in AGENTS for s in all_specs().values() for a in s.agents)


# ------------------------------------------------------------ catalogue --
def test_clean_documents_have_no_issues(repo: Path) -> None:
    report = sync.check(repo, now=NOW)
    assert report.issues == []
    assert report.ok(strict=True)


def test_a_registry_loop_without_a_catalogue_row_is_drift(repo: Path) -> None:
    (repo / "LOOP.md").write_text(_catalogue(all_specs(), drop="observability-triage"))
    report = sync.check(repo, now=NOW)
    assert _kinds(report) == {("LOOP.md", "observability-triage", "missing")}
    assert not report.ok()


def test_a_registry_row_for_a_loop_that_does_not_exist_is_an_orphan(repo: Path) -> None:
    extra = "| `ci-sweeper` | registry | daily | L1 | 0 | no | x |"
    (repo / "LOOP.md").write_text(_catalogue(all_specs(), extra=extra))
    assert ("LOOP.md", "ci-sweeper", "orphan") in _kinds(sync.check(repo, now=NOW))


def test_a_tool_row_for_a_tool_not_installed_is_unverified_not_drift(repo: Path) -> None:
    extra = "| `rill-coverage` | `rill` tool | daily | L1 | 0 | no | x |"
    (repo / "LOOP.md").write_text(_catalogue(all_specs(), extra=extra))
    report = sync.check(repo, now=NOW)
    assert report.issues == []
    assert any("rill-coverage" in u for u in report.unverified)


@pytest.mark.parametrize(
    ("old", "new", "kind"),
    [
        ("| every 2h | L1 | 4,000 |", "| hourly | L1 | 4,000 |", "cadence"),
        ("| every 2h | L1 | 4,000 |", "| every 2h | L2 | 4,000 |", "born"),
        ("| every 2h | L1 | 4,000 |", "| every 2h | L1 | 40,000 |", "budget"),
        ("| every 2h | L1 | 4,000 | no |", "| every 2h | L1 | 4,000 | yes |", "writes"),
        ("| `freshness-triage` | registry |", "| `freshness-triage` | `evidence` tool |", "owner"),
    ],
)
def test_each_catalogue_field_is_held_to_the_registry(repo: Path, old: str, new: str, kind: str) -> None:
    text = (repo / "LOOP.md").read_text()
    assert old in text
    (repo / "LOOP.md").write_text(text.replace(old, new, 1))
    assert _kinds(sync.check(repo, now=NOW)) == {("LOOP.md", "freshness-triage", kind)}


def test_proposes_is_how_the_catalogue_spells_a_loop_that_writes_nothing_itself(repo: Path) -> None:
    text = (repo / "LOOP.md").read_text()
    old = "| on dbt failure | L1 | 12,000 | no |"
    (repo / "LOOP.md").write_text(text.replace(old, old.replace("| no |", "| proposes |")))
    assert sync.check(repo, now=NOW).issues == []


def test_a_row_listed_twice_is_reported(repo: Path) -> None:
    extra = "| `pii-audit` | registry | weekly | L1 | 0 | no | x |"
    (repo / "LOOP.md").write_text(_catalogue(all_specs(), extra=extra))
    assert ("LOOP.md", "pii-audit", "duplicate") in _kinds(sync.check(repo, now=NOW))


def test_a_stated_daily_ceiling_must_be_the_runners(repo: Path) -> None:
    text = (repo / "LOOP.md").read_text().replace(f"{DEFAULT_DAILY_BUDGET:,}", "500,000")
    (repo / "LOOP.md").write_text(text)
    assert ("LOOP.md", "", "ceiling") in _kinds(sync.check(repo, now=NOW))


def test_a_missing_catalogue_table_is_drift_not_silence(repo: Path) -> None:
    (repo / "LOOP.md").write_text("# LOOP.md\n\nNo table here.\n")
    assert _kinds(sync.check(repo, now=NOW)) == {("LOOP.md", "", "missing")}


# --------------------------------------------------------------- budget --
def test_a_loop_without_a_budget_row_is_drift(repo: Path) -> None:
    (repo / "loop-budget.md").write_text(_budget(all_specs(), drop="expectations-refresher"))
    assert _kinds(sync.check(repo, now=NOW)) == {("loop-budget.md", "expectations-refresher", "missing")}


def test_the_documented_model_is_the_routed_one(repo: Path) -> None:
    text = (repo / "loop-budget.md").read_text()
    row = next(line for line in text.splitlines() if line.startswith("| `freshness-triage`"))
    (repo / "loop-budget.md").write_text(text.replace(row, row.replace("haiku-4-5", "sonnet-5")))
    assert _kinds(sync.check(repo, now=NOW)) == {("loop-budget.md", "freshness-triage", "model")}


def test_the_documented_effort_is_the_one_sent(repo: Path) -> None:
    text = (repo / "loop-budget.md").read_text()
    row = next(line for line in text.splitlines() if line.startswith("| `metric-gap-harvester`"))
    (repo / "loop-budget.md").write_text(text.replace(row, row.replace("| low |", "| high |")))
    assert _kinds(sync.check(repo, now=NOW)) == {("loop-budget.md", "metric-gap-harvester", "effort")}


def test_a_free_loop_documented_with_a_model_is_drift(repo: Path) -> None:
    text = (repo / "loop-budget.md").read_text()
    row = next(line for line in text.splitlines() if line.startswith("| `pii-audit`"))
    (repo / "loop-budget.md").write_text(text.replace(row, "| `pii-audit` | 0 | opus-5 | — | — | x |"))
    assert _kinds(sync.check(repo, now=NOW)) == {("loop-budget.md", "pii-audit", "model")}


# ------------------------------------------------------------- registry --
def test_registry_invariants_on_spend() -> None:
    specs = {
        "priced": LoopSpec("priced", "d", "L1", "daily", 1_000, agents=("freshness_triage",)),
        "unpriced": LoopSpec("unpriced", "d", "L1", "daily", 1_000),
        "unbounded": LoopSpec("unbounded", "d", "L1", "daily", 0, agents=("fix_drafter",)),
        "unrouted": LoopSpec("unrouted", "d", "L1", "daily", 1_000, agents=("no_such_agent",)),
        "free": LoopSpec("free", "d", "L1", "daily", 0),
    }
    found = {(i.loop, i.kind) for i in sync.registry_issues(specs)}
    assert found == {("unpriced", "agents"), ("unbounded", "budget"), ("unrouted", "agents")}


# ---------------------------------------------------------------- state --
def test_a_spine_older_than_the_limit_is_stale(repo: Path) -> None:
    (repo / "STATE.md").write_text(_state(NOW - timedelta(days=98)))
    report = sync.check(repo, now=NOW)
    assert _kinds(report) == {("STATE.md", "", "stale")}
    assert report.ok() and not report.ok(strict=True)  # a warning, not drift
    assert "98 days" in report.issues[0].message


def test_the_age_limit_is_the_callers(repo: Path) -> None:
    (repo / "STATE.md").write_text(_state(NOW - timedelta(days=10)))
    assert sync.check(repo, now=NOW, max_age_days=14).issues == []


def test_a_spine_with_no_last_run_line_is_stale(repo: Path) -> None:
    (repo / "STATE.md").write_text("# Loop State\n\n## Watch list\n\n- (empty)\n")
    assert _kinds(sync.check(repo, now=NOW)) == {("STATE.md", "", "stale")}


def test_a_section_for_a_project_that_is_gone_is_an_orphan(repo: Path) -> None:
    sections = "### acme/acme-us · loops\n\n- [pii-audit] x\n\n### initech/core · loops\n\n- [pii-audit] y"
    (repo / "STATE.md").write_text(_state(NOW, sections=sections))
    issues = sync.check(repo, now=NOW).issues
    assert [(i.kind, "initech/core" in i.message) for i in issues] == [("orphan", True)]


def test_a_watch_list_entry_naming_no_loop_is_an_orphan(repo: Path) -> None:
    (repo / "STATE.md").write_text(_state(NOW, watch="- index-refresher at L2\n- ci-sweeper at L2"))
    assert _kinds(sync.check(repo, now=NOW)) == {("STATE.md", "ci-sweeper", "orphan")}


# ------------------------------------------------------------------ cli --
def test_cli_exits_1_on_drift_and_0_on_a_stale_spine(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(repo)
    (repo / "STATE.md").write_text(_state(datetime.now(UTC) - timedelta(days=30)))

    res = CliRunner().invoke(cli.app, ["loop", "sync"])
    assert res.exit_code == 0, res.output
    assert "STATE.md" in res.output

    assert CliRunner().invoke(cli.app, ["loop", "sync", "--strict"]).exit_code == 1

    (repo / "LOOP.md").write_text(_catalogue(all_specs(), drop="pii-audit"))
    res = CliRunner().invoke(cli.app, ["loop", "sync", "--json"])
    assert res.exit_code == 1
    assert '"kind": "missing"' in res.output
