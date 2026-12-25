"""A check that guards pull requests can never be switched off by a schedule.

GitHub disables any workflow with a `schedule:` trigger once a public
repository has gone 60 days without activity, and a workflow disabled that way
runs for no event at all. On 12 December 2026 that silenced `ai-governance.yml`
— the ASQAV report, the provenance chain, the AIR baseline — on every pull
request until 20 December, and nothing said so: an absent check reads as green.

  every PR gets both reports      the ASQAV scan and the PR impact report (with
                                  its architecture diagram) trigger on every
                                  pull request, with no path filter

  no schedule on a PR workflow    a workflow that runs on pull requests or
                                  pushes carries no `schedule:`; its nightly
                                  run is dispatched by nightly.yml

  the dispatcher is complete      every workflow nightly.yml dispatches exists,
                                  accepts a dispatch, and does not behave
                                  differently for it than for a schedule

  the keepalive cannot sleep      workflows-awake.yml has no schedule, runs on
                                  pull requests and merges, and re-enables only
                                  what GitHub disabled — never a person's choice
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from conftest import REPO_ROOT

WORKFLOWS = REPO_ROOT / ".github" / "workflows"
EVENT_FREE = {"schedule", "workflow_dispatch"}


def _load(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _triggers(doc: dict[str, Any]) -> dict[str, Any]:
    # PyYAML reads the bare key `on:` as the boolean True.
    on = doc.get(True, doc.get("on")) or {}
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return dict.fromkeys(on)
    return dict(on)


ALL = sorted(WORKFLOWS.glob("*.yml")) + sorted(WORKFLOWS.glob("*.yaml"))


@pytest.mark.parametrize("name", ["ai-governance.yml", "pr-report.yml"])
def test_both_pr_reports_run_on_every_pull_request(name: str) -> None:
    on = _triggers(_load(WORKFLOWS / name))
    assert "pull_request" in on, f"{name} must run on pull requests"
    pr = on["pull_request"] or {}
    narrowing = {"paths", "paths-ignore", "branches", "branches-ignore"} & set(pr)
    assert not narrowing, f"{name} narrows its pull requests with {sorted(narrowing)}; every PR gets the report"
    assert "schedule" not in on, f"{name} has a schedule, so GitHub's inactivity rule can switch it off"


def test_the_asqav_scan_is_not_skipped_on_a_pull_request() -> None:
    job = _load(WORKFLOWS / "ai-governance.yml")["jobs"]["compliance-scan"]
    assert "if" not in job, "a job-level condition on the ASQAV scan would skip pull requests"
    steps = [s for s in job["steps"] if "uses" in s and "asqav-compliance" in str(s["uses"])]
    assert steps, "the scan step runs the pinned scanner"
    assert steps[0].get("with", {}).get("github-token"), "it needs a token to post the report on the PR"


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.name)
def test_no_workflow_that_guards_an_event_carries_a_schedule(path: Path) -> None:
    on = _triggers(_load(path))
    if "schedule" not in on:
        return
    events = sorted(set(on) - EVENT_FREE)
    assert not events, (
        f"{path.name} has a schedule *and* {events}: once GitHub disables it for inactivity, "
        f"those stop too. Drop the schedule and add the workflow to nightly.yml's matrix."
    )


def _dispatched() -> list[dict[str, str]]:
    doc = _load(WORKFLOWS / "nightly.yml")
    return list(doc["jobs"]["dispatch"]["strategy"]["matrix"]["include"])


def test_the_dispatcher_runs_only_what_exists_and_covers_its_crons() -> None:
    doc = _load(WORKFLOWS / "nightly.yml")
    crons = {s["cron"] for s in _triggers(doc)["schedule"]}
    entries = _dispatched()
    assert entries
    for e in entries:
        target = WORKFLOWS / e["workflow"]
        assert target.exists(), f"nightly.yml dispatches {e['workflow']}, which does not exist"
        on = _triggers(_load(target))
        assert "workflow_dispatch" in on, f"{e['workflow']} cannot be dispatched"
        assert "schedule" not in on, f"{e['workflow']} would run twice a night"
        assert e["cron"] in crons, f"{e['workflow']} is due at {e['cron']}, which nightly.yml never fires"
    assert crons == {e["cron"] for e in entries}, "a cron with nothing to dispatch"
    assert len({e["workflow"] for e in entries}) == len(entries), "a workflow dispatched twice"


def test_a_dispatched_workflow_treats_dispatch_as_it_treated_schedule() -> None:
    """Under nightly.yml `event_name` is `workflow_dispatch`, not `schedule`. A
    line that tests for `schedule` must test for `workflow_dispatch` alongside
    it, or the nightly run would quietly take a different branch."""
    for e in _dispatched():
        for n, line in enumerate((WORKFLOWS / e["workflow"]).read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            if "'schedule'" in line or '"schedule"' in line:
                assert "workflow_dispatch" in line, f"{e['workflow']}:{n} branches on schedule alone: {line.strip()}"


@pytest.mark.parametrize("name", ["workflows-awake.yml", "nightly.yml"])
def test_the_keepalive_reenables_only_what_github_disabled(name: str) -> None:
    doc = _load(WORKFLOWS / name)
    assert doc["permissions"].get("actions") == "write"
    scripts = "\n".join(s.get("run", "") for job in doc["jobs"].values() for s in job.get("steps", []))
    runs = "\n".join(ln for ln in scripts.splitlines() if not ln.lstrip().startswith("#"))
    assert '.state == "disabled_inactivity"' in runs
    assert "disabled_manually" not in runs, "a workflow a person disabled stays disabled"


def test_the_keepalive_itself_cannot_be_disabled_for_inactivity() -> None:
    on = _triggers(_load(WORKFLOWS / "workflows-awake.yml"))
    assert "schedule" not in on
    assert "pull_request" in on and "push" in on, "it wakes on the events that keep happening"
