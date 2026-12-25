"""`pf loop cost`: whether a family's budget can hold its own schedule.

The failure this exists for is quiet. A daily budget sized for "each loop runs
once" opens the breaker part-way through the day once a loop runs every few
hours across several sisters, and every loop after that point is refused —
which from the schedule's side looks like loops that simply did not run. So
what is pinned: cadence is read the way people write it, the estimate prices
the routed model rather than a guess, a group's own overrides change it, and
the ceiling is compared against that family's budget, not the platform's.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pf import cli
from pf.agents.base import AGENTS
from pf.agents.models import MODELS
from pf.loops import cost
from pf.loops.registry import SPECS
from typer.testing import CliRunner

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("cadence", "per_day"),
    [
        ("every 2h", 12.0),
        ("every 6h", 4.0),
        ("every 30m", 48.0),
        ("every 2 days", 0.5),
        ("hourly", 24.0),
        ("daily", 1.0),
        ("daily, after the US futures close (weekdays)", 1.0),
        ("weekly", 1 / 7),
        ("on dbt failure", None),
        ("pre-commit", None),
        ("on manifest change", None),
    ],
)
def test_cadence_is_read_the_way_people_write_it(cadence: str, per_day: float | None) -> None:
    assert cost.runs_per_day(cadence) == per_day


def test_price_is_the_routed_models_blended_rate() -> None:
    haiku = MODELS["claude-haiku-4-5"]
    assert cost.usd_per_token("claude-haiku-4-5", 0.8) == pytest.approx(
        (0.8 * haiku.usd_in + 0.2 * haiku.usd_out) / 1e6
    )
    # an unknown model over-reports, at Opus rates
    assert cost.usd_per_token("no-such-model") == cost.usd_per_token("claude-opus-5")


# ------------------------------------------------------------ the repo --
def _group(
    root: Path,
    name: str,
    *,
    lifecycle: str = "active",
    daily_tokens: int | None = 40_000,
    projects: int = 2,
    loops_yaml: str = "",
) -> None:
    gdir = root / "groups" / name
    for i in range(projects):
        (gdir / "projects" / f"{name}-{i}").mkdir(parents=True)
    budget = "null" if daily_tokens is None else str(daily_tokens)
    (gdir / "group.yaml").write_text(f"group: {name}\nlifecycle: {lifecycle}\nbudget:\n  daily_tokens: {budget}\n")
    if loops_yaml:
        (gdir / "loops.yaml").write_text(loops_yaml)


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    (tmp_path / "platform").mkdir()
    return tmp_path


def _loop(costs: list[cost.GroupCost], group: str, loop: str) -> cost.LoopCost:
    g = next(c for c in costs if c.group == group)
    return next(lc for lc in g.loops if lc.loop == loop)


def test_a_scheduled_loop_costs_runs_times_projects_times_budget(root: Path) -> None:
    _group(root, "acme", projects=2)
    lc = _loop(cost.estimate(root, now=NOW), "acme", "freshness-triage")
    spec = SPECS["freshness-triage"]
    assert (lc.runs_per_day, lc.units, lc.assumed) == (12.0, 2, False)
    assert lc.tokens_per_day == 12 * 2 * spec.token_budget
    assert lc.model == AGENTS[spec.agents[0]].model
    assert lc.usd_per_day == pytest.approx(lc.tokens_per_day * cost.usd_per_token(lc.model))


def test_an_event_driven_loop_uses_the_stated_assumption(root: Path) -> None:
    _group(root, "acme", projects=1)
    lc = _loop(cost.estimate(root, events_per_day=3, now=NOW), "acme", "test-failure-triage")
    assert lc.assumed and lc.runs_per_day == 3
    assert lc.tokens_per_day == 3 * SPECS["test-failure-triage"].token_budget


def test_a_free_loop_costs_nothing(root: Path) -> None:
    _group(root, "acme")
    lc = _loop(cost.estimate(root, now=NOW), "acme", "pii-audit")
    assert (lc.model, lc.tokens_per_day, lc.usd_per_day) == ("", 0, 0.0)


def test_the_groups_own_overrides_change_the_estimate(root: Path) -> None:
    _group(
        root,
        "acme",
        projects=1,
        loops_yaml=(
            "version: 1\nloops:\n"
            "  freshness-triage: {cadence: 'daily, after the close'}\n"
            "  observability-triage: {enabled: false, reason: no elementary here}\n"
        ),
    )
    costs = cost.estimate(root, now=NOW)
    assert _loop(costs, "acme", "freshness-triage").tokens_per_day == SPECS["freshness-triage"].token_budget
    assert "observability-triage" not in {lc.loop for lc in costs[0].loops}


def test_a_ceiling_above_the_familys_budget_says_when_the_breaker_opens(root: Path) -> None:
    _group(root, "acme", daily_tokens=40_000, projects=3)
    (g,) = cost.estimate(root, now=NOW)
    assert g.over_budget
    assert g.hours_until_breaker == pytest.approx(24 * 40_000 / g.tokens_per_day)


def test_the_budget_is_the_familys_not_the_platforms(root: Path) -> None:
    _group(root, "rich", daily_tokens=10_000_000, projects=3)
    _group(root, "plain", daily_tokens=None, projects=1)  # silent manifest: the platform default
    costs = {c.group: c for c in cost.estimate(root, now=NOW)}
    assert not costs["rich"].over_budget and costs["rich"].hours_until_breaker is None
    from pf.loops.runner import DEFAULT_DAILY_BUDGET

    assert costs["plain"].daily_budget == DEFAULT_DAILY_BUDGET


def test_a_paused_family_is_priced_but_marked_as_not_running(root: Path) -> None:
    _group(root, "acme", lifecycle="provisioned")
    (g,) = cost.estimate(root, now=NOW)
    assert not g.runs_loops and g.tokens_per_day > 0


def test_actual_spend_reads_only_the_window(root: Path) -> None:
    _group(root, "acme")
    entries = [
        {
            "loop": "freshness-triage",
            "group": "acme",
            "project": "acme-0",
            "outcome": "ok",
            "started_at": (NOW - timedelta(days=1)).isoformat(),
            "tokens_used": 7_000,
        },
        {
            "loop": "freshness-triage",
            "group": "acme",
            "project": "acme-0",
            "outcome": "ok",
            "started_at": (NOW - timedelta(days=30)).isoformat(),
            "tokens_used": 999_999,
        },
    ]
    (root / "groups" / "acme" / "loop-ledger.json").write_text(json.dumps(entries))
    lc = _loop(cost.estimate(root, window_days=7, now=NOW), "acme", "freshness-triage")
    assert lc.actual_tokens_per_day == pytest.approx(7_000 / 7)


# ------------------------------------------------------------------ cli --
def test_check_fails_only_for_a_running_family_that_cannot_afford_its_schedule(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(root)
    _group(root, "paused", lifecycle="provisioned", daily_tokens=1_000)
    assert CliRunner().invoke(cli.app, ["loop", "cost", "--check"]).exit_code == 0

    _group(root, "live", daily_tokens=1_000)
    res = CliRunner().invoke(cli.app, ["loop", "cost", "--check", "--json"])
    assert res.exit_code == 1
    live = next(c for c in json.loads(res.output) if c["group"] == "live")
    assert live["over_budget"] and live["runs_loops"]

    assert CliRunner().invoke(cli.app, ["loop", "cost", "--group", "live"]).exit_code == 0
