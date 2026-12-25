"""`.github/rulesets/main.json`: branch protection as code, and safe to apply.

loop-engineering ships its main-branch ruleset as a file
(`.github/ruleset-main-protection.json`) and applies it with `gh api`. Here
the file is held to the one property that decides whether applying it helps
or hurts: **every required check must run on every pull request.** A required
check from a path-filtered workflow — `platform-tests` runs only when
`platform/**` changes — never reports on a docs-only PR, and GitHub waits for
it forever. So a check is only allowed into the ruleset if its workflow
triggers on `pull_request` with no `paths`/`paths-ignore`/`branches` filter
and its job has no `if:`.

Two choices in the file are deliberate and pinned so changing them is a
reviewed decision rather than an edit:

* **No required approvals.** The maintainers are one person behind two
  accounts; an approval count would be self-review with extra steps. What is
  required is that nothing reaches main except through a pull request whose
  checks passed.
* **One bypass actor: GitHub Actions (integration 15368).** `agent-context`'s
  `heal-main` job pushes regenerated context straight to main; without the
  bypass the ruleset would break the self-heal. Any other bypass — a person, a
  team — would let a human route around the gate, and is refused here.

Applying it is an organisation-admin action, never a loop's:
`gh api -X POST repos/<owner>/<repo>/rulesets --input .github/rulesets/main.json`.
`pf dora audit`'s `rts-16-branch-protection` reads active rulesets, so once it
is applied the check passes on it.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml
from conftest import REPO_ROOT

RULESET = REPO_ROOT / ".github" / "rulesets" / "main.json"
GITHUB_ACTIONS_APP = 15368


def _ruleset() -> dict:
    return json.loads(RULESET.read_text(encoding="utf-8"))


def _rule(doc: dict, kind: str) -> dict | None:
    return next((r for r in doc["rules"] if r["type"] == kind), None)


def _unfiltered_pr_checks() -> dict[str, str]:
    """Check name → workflow, for every job that runs on every pull request."""
    out: dict[str, str] = {}
    for path in sorted((REPO_ROOT / ".github" / "workflows").glob("*.yml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        on = doc.get(True, doc.get("on")) or {}  # YAML 1.1 reads a bare `on:` as True
        if isinstance(on, str):
            on = {on: None}
        elif isinstance(on, list):
            on = dict.fromkeys(on)
        if "pull_request" not in on:
            continue
        trigger = on["pull_request"] or {}
        if any(trigger.get(k) for k in ("paths", "paths-ignore", "branches", "branches-ignore")):
            continue
        for key, job in (doc.get("jobs") or {}).items():
            if not job.get("if"):
                out[str(job.get("name") or key)] = path.name
    return out


def test_the_ruleset_protects_main_from_force_pushes_deletion_and_direct_pushes() -> None:
    doc = _ruleset()
    assert doc["target"] == "branch" and doc["enforcement"] == "active"
    assert doc["conditions"]["ref_name"]["include"] == ["~DEFAULT_BRANCH"]
    for kind in ("deletion", "non_fast_forward", "pull_request", "required_status_checks"):
        assert _rule(doc, kind) is not None, f"no {kind} rule"


def test_every_required_check_runs_on_every_pull_request() -> None:
    required = [
        c["context"] for c in _rule(_ruleset(), "required_status_checks")["parameters"]["required_status_checks"]
    ]
    assert required, "a ruleset with no required check guards nothing a direct push could not"
    runs = _unfiltered_pr_checks()
    blocked = [c for c in required if c not in runs]
    assert not blocked, (
        f"{blocked} would block every pull request that does not trigger them: "
        f"require only checks from unfiltered, unconditional PR jobs: {sorted(runs)}"
    )


def test_a_path_filtered_suite_is_not_required() -> None:
    # The trap the previous test exists for, named: requiring it would wait
    # forever on any PR that leaves platform/ alone.
    required = {
        c["context"] for c in _rule(_ruleset(), "required_status_checks")["parameters"]["required_status_checks"]
    }
    assert "suite" not in required and "suite" not in _unfiltered_pr_checks()


def test_only_github_actions_may_bypass() -> None:
    bypass = _ruleset()["bypass_actors"]
    assert bypass == [{"actor_id": GITHUB_ACTIONS_APP, "actor_type": "Integration", "bypass_mode": "always"}]


def test_a_merge_needs_a_pull_request_not_a_second_account() -> None:
    params = _rule(_ruleset(), "pull_request")["parameters"]
    assert params["required_approving_review_count"] == 0
    assert params["dismiss_stale_reviews_on_push"] is True


# ---------------------------------------- the DORA check reads rulesets --
class _Gh:
    """A `gh` that answers the three calls `_branch_protection` makes."""

    def __init__(self, classic: int, rules: list | None) -> None:
        self.classic, self.rules = classic, rules

    def __call__(self, cmd: list[str], **_: object) -> subprocess.CompletedProcess:
        if cmd[1:3] == ["repo", "view"]:
            return subprocess.CompletedProcess(cmd, 0, "Atomz-org/data-platform main\n", "")
        if cmd[2].endswith("/protection"):
            body = json.dumps({"required_pull_request_reviews": {"required_approving_review_count": 1},
                               "required_status_checks": {"contexts": ["check"]}})
            return (
                subprocess.CompletedProcess(cmd, 0, body, "")
                if self.classic == 0
                else subprocess.CompletedProcess(cmd, 1, "", "Branch not protected (HTTP 404)")
            )
        if "/rules/branches/" in cmd[2]:
            if self.rules is None:
                return subprocess.CompletedProcess(cmd, 1, "", "Not Found (HTTP 404)")
            return subprocess.CompletedProcess(cmd, 0, json.dumps(self.rules), "")
        raise AssertionError(cmd)


@pytest.mark.parametrize(
    ("classic", "rules", "status"),
    [
        (0, None, "pass"),  # classic protection, as before
        (
            1,
            [{"type": t} for t in ("deletion", "non_fast_forward", "pull_request", "required_status_checks")],
            "pass",
        ),  # this ruleset, applied
        (1, [{"type": "deletion"}], "fail"),  # a ruleset that guards nothing that matters
        (1, [], "fail"),  # neither
        (1, None, "fail"),  # rules endpoint unavailable: unprotected, as before
    ],
)
def test_branch_protection_accepts_a_ruleset(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, classic: int, rules: list | None, status: str
) -> None:
    from pf.aidf.dora import audit

    monkeypatch.setattr(audit.shutil, "which", lambda _: "/usr/bin/gh")
    monkeypatch.setattr(audit.subprocess, "run", _Gh(classic, rules))
    got, detail = audit._branch_protection(tmp_path)
    assert got == status, detail
    if rules and status == "fail":
        assert "no pull request rule" in detail and "force pushes allowed" in detail


def test_the_applied_ruleset_satisfies_the_dora_check(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from pf.aidf.dora import audit

    applied = [{"type": r["type"]} for r in _ruleset()["rules"]]
    monkeypatch.setattr(audit.shutil, "which", lambda _: "/usr/bin/gh")
    monkeypatch.setattr(audit.subprocess, "run", _Gh(1, applied))
    assert audit._branch_protection(tmp_path)[0] == "pass"
