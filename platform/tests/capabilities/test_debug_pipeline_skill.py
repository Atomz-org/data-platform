"""The dlt-ingest debug-pipeline skill, checked against the dlt it drives.

The skill tells an agent which dlt command answers which question, and one of
its claims is load-bearing: since dlt 1.30 a job that fails terminally is put
back in the package's queue rather than in `failed_jobs/`, so `dlt pipeline
<name> failed-jobs` does not see it. An agent that trusts `failed-jobs` reports
"no failed jobs" for the failure it was asked to debug.

So the evidence is twofold. Every dlt command and `load-package` action the
skill names resolves in the installed dlt's CLI, and the behaviour the skill
describes is what the installed dlt does — run against a real package store,
not read from prose. When dlt moves either, this fails at the `uv.lock` bump
rather than in a session.
"""

from __future__ import annotations

import functools
import re
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import REPO_ROOT

TOOLKITS = REPO_ROOT / "platform" / "toolkits"
SKILL = TOOLKITS / "dlt-ingest" / "skills" / "debug-pipeline" / "SKILL.md"
DLT = Path(sys.executable).parent / "dlt"


def _text() -> str:
    return SKILL.read_text(encoding="utf-8")


@functools.cache
def _choices(*args: str) -> frozenset[str]:
    """The `{a,b,c}` choice set the first time a usage line lists one."""
    out = subprocess.run([str(DLT), *args, "--help"], capture_output=True, text=True, check=True).stdout
    m = re.search(r"\{([a-z,-]+)\}", out)
    assert m, f"`dlt {' '.join(args)} --help` lists no choices"
    return frozenset(m.group(1).split(","))


def _shipped_skills() -> set[str]:
    return {p.name for p in TOOLKITS.glob("*/skills/*") if p.is_dir()}


def _subcommands() -> set[str]:
    """`dlt pipeline <name> X`, plus every bare hyphenated name in backticks
    that is not one of our own skills (`failed-jobs`, `abort-packages`)."""
    text = _text()
    named = set(re.findall(r"dlt pipeline <name> ([a-z][a-z-]*)", text))
    bare = set(re.findall(r"`([a-z]+(?:-[a-z]+)+)`", text)) - _shipped_skills()
    return named | bare


def _package_actions() -> set[str]:
    return set(re.findall(r"load-package <load_id> ([a-z][a-z-]*)", _text()))


def test_the_skill_is_addressable() -> None:
    assert _text().startswith("---\nname: debug-pipeline\n")


def test_it_names_the_commands_the_fix_rests_on() -> None:
    # Guards the parsers below as much as the skill: if the regexes stopped
    # matching, every parametrized case would vanish and the file would pass.
    assert {"failed-jobs", "load-package", "abort-packages"} <= _subcommands()
    assert {"job", "fail-job", "abort"} <= _package_actions()


@pytest.mark.parametrize("sub", sorted(_subcommands()))
def test_every_dlt_pipeline_command_it_names_exists(sub: str) -> None:
    assert sub in _choices("pipeline"), f"`dlt pipeline <name> {sub}` is in the skill, not in dlt"


@pytest.mark.parametrize("action", sorted(_package_actions()))
def test_every_load_package_action_it_names_exists(action: str) -> None:
    assert action in _choices("pipeline", "x", "load-package"), (
        f"`load-package <load_id> {action}` is in the skill, not in dlt"
    )


def test_the_platform_runs_with_the_defaults_the_skill_assumes() -> None:
    # The retry path is taken only when failed jobs raise and nothing
    # auto-aborts. Those are dlt's defaults, and no project overrides them;
    # if either default moves, the skill's step 2 describes another dlt.
    from dlt.load.configuration import LoaderConfiguration
    from dlt.load.exceptions import LoadClientJobTerminalRetry  # noqa: F401 — named in the skill

    cfg = LoaderConfiguration()
    assert cfg.raise_on_failed_jobs is True
    assert not getattr(cfg, "auto_abort_on_terminal_error", False)
    assert "LoadClientJobTerminalRetry" in _text()


def test_a_terminally_failed_job_is_queued_not_failed(tmp_path: Path) -> None:
    """The claim itself: what the loader does on a terminal failure leaves
    nothing for `failed-jobs` to find. `failed-jobs` reads `failed_jobs/` via
    `list_failed_jobs`; `Load` calls `retry_job(..., "terminal")`."""
    from dlt.common.storages import FileStorage
    from dlt.common.storages.load_package import PackageStorage, ParsedLoadJobFileName

    store = PackageStorage(FileStorage(str(tmp_path), makedirs=True), "new")
    load_id = "1700000000.1"
    store.create_package(load_id)
    job = ParsedLoadJobFileName("events", "abc123", 0, "jsonl").file_name()
    started = store.get_job_state_folder_path(load_id, PackageStorage.STARTED_JOBS_FOLDER)
    store.storage.save(f"{started}/{job}", "{}")

    moved = store.retry_job(load_id, job, "destination refused the row", "terminal")

    assert Path(moved).parent.name == PackageStorage.NEW_JOBS_FOLDER
    assert store.list_new_jobs(load_id), "the job is queued for another attempt"
    assert store.list_failed_jobs(load_id) == [], "and failed-jobs has nothing to show"
