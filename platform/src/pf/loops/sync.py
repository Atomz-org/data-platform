"""Drift between the loop registry and every document that restates it.

loop-engineering ships `loop-sync` (vendor/loop-engineering/tools/loop-sync):
it checks that the loop files exist and that STATE.md and LOOP.md look alike.
Here the registry is code, so the question can be sharper — does each
document still say what the code does?

Three restatements are checked, because each one drifted without anything
noticing:

* **LOOP.md's catalogue** — name, owner, cadence, born level, budget, writes.
  `observability-triage` and `expectations-refresher` ran with no row: the
  page people read to learn what runs listed a subset of it.
* **loop-budget.md's routing** — budget, model and effort per loop.
  `pf.agents.base.AGENTS` says it mirrors that file ("keep them in sync"), and
  nothing kept them in sync.
* **STATE.md's age and scope** — every `pf loop run-all` rewrites the spine,
  so a `Last run:` weeks old means no loop has run. Nothing else notices,
  because a stale spine reads exactly like a quiet platform.

And one invariant of the registry itself: a loop that spends tokens names the
agents it calls (`LoopSpec.agents`), and a loop that names an agent has a
budget — the runner reads a zero budget as "no ceiling", not as "no calls".

A tool's loop is checked when the tool is installed. When it is not, its row
is reported as unverified rather than as drift: the catalogue is right to list
a loop this checkout cannot load.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from pf.loops.runner import DEFAULT_DAILY_BUDGET, LoopSpec, _state_sections

Severity = Literal["error", "warn"]

CATALOGUE = "LOOP.md"
BUDGET = "loop-budget.md"
STATE = "STATE.md"
REGISTRY = "registry"

#: The column a cell must sit under for a row to be read as that loop's claim.
CATALOGUE_COLUMNS = ("Owner", "Cadence", "Born", "Budget/run", "Writes")
BUDGET_COLUMNS = ("Budget/run", "Model", "Effort")

#: How the catalogue spells `LoopSpec.writes`. `proposes` is a loop that writes
#: nothing itself: its proposals go through `pf.loops.actions`, at the level
#: the loop has earned.
_WRITES = {"yes": True, "no": False, "proposes": False}
_SEPARATOR = re.compile(r"^:?-{3,}:?$")
_CEILING = re.compile(r"Daily (?:budget|ceiling) across all loops: \*\*([\d,]+) tokens\*\*")
_LAST_RUN = re.compile(r"^Last run: (\S+)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Issue:
    """One place a document and the code disagree, or the spine has gone stale."""

    severity: Severity
    where: str  # the file the claim is in, or `registry`
    loop: str  # the loop the claim is about; "" for a file-level issue
    kind: str  # missing · orphan · duplicate · owner · cadence · … · stale
    message: str

    def line(self) -> str:
        subject = f"`{self.loop}` " if self.loop else ""
        return f"{self.where}: {subject}{self.message}"


@dataclass
class Report:
    issues: list[Issue] = field(default_factory=list)
    #: Rows that could not be checked here, each with the reason.
    unverified: list[str] = field(default_factory=list)

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "warn"]

    def ok(self, strict: bool = False) -> bool:
        return not (self.issues if strict else self.errors)

    def to_dict(self) -> dict[str, Any]:
        return {"issues": [asdict(i) for i in self.issues], "unverified": self.unverified}


# ----------------------------------------------------------- markdown ----
def _cells(line: str) -> list[str]:
    return [re.sub(r"[`*]", "", c).strip() for c in line.strip().strip("|").split("|")]


def tables(text: str) -> list[list[list[str]]]:
    """Every pipe table in a markdown file: rows of cells, separator dropped,
    backticks and bold stripped. Short rows stay short — the reader pads."""
    out: list[list[list[str]]] = []
    current: list[list[str]] = []
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            cells = _cells(line)
            if any(cells) and all(_SEPARATOR.match(c) for c in cells if c):
                continue
            current.append(cells)
        elif current:
            out.append(current)
            current = []
    if current:
        out.append(current)
    return out


def loop_table(text: str, columns: tuple[str, ...]) -> tuple[dict[str, dict[str, str]], list[str]] | None:
    """The first table headed `Loop` that has every column in `columns`.

    Returns its rows keyed by loop name (each a lower-cased header → cell map)
    and the names listed more than once, or None when no such table exists. A
    duplicate keeps its first row: two rows that disagree hide drift, so the
    duplicate is itself reported.
    """
    wanted = {c.lower() for c in columns}
    for rows in tables(text):
        header = [h.lower() for h in rows[0]]
        if not header or header[0] != "loop" or not wanted <= set(header):
            continue
        found: dict[str, dict[str, str]] = {}
        duplicates: list[str] = []
        for row in rows[1:]:
            name = row[0]
            if not name:
                continue
            if name in found:
                duplicates.append(name)
                continue
            found[name] = {h: (row[i] if i < len(row) else "") for i, h in enumerate(header)}
        return found, duplicates
    return None


def _int(cell: str) -> int | None:
    c = cell.replace(",", "").replace("_", "").strip()
    if c in ("", "—", "–", "-"):
        return 0
    return int(c) if c.isdigit() else None


def _model(name: str) -> str:
    return name.strip().removeprefix("claude-")


# ------------------------------------------------------------- checks ----
def registry_issues(specs: dict[str, LoopSpec]) -> list[Issue]:
    """What the registry must say about spend before any document can agree with it."""
    from pf.agents.base import AGENTS

    out: list[Issue] = []
    for name, s in specs.items():
        unknown = [a for a in s.agents if a not in AGENTS]
        if unknown:
            out.append(
                Issue(
                    "error",
                    REGISTRY,
                    name,
                    "agents",
                    f"names {', '.join(unknown)}, which pf.agents.base.AGENTS does not route",
                )
            )
        if s.token_budget and not s.agents:
            out.append(
                Issue(
                    "error",
                    REGISTRY,
                    name,
                    "agents",
                    f"spends up to {s.token_budget:,} tokens a run but names no routed agent — "
                    "its cost cannot be priced and its documented model cannot be checked",
                )
            )
        if s.agents and not s.token_budget:
            out.append(
                Issue(
                    "error",
                    REGISTRY,
                    name,
                    "budget",
                    f"calls {', '.join(s.agents)} with a zero budget, which the runner reads as no ceiling at all",
                )
            )
    return out


def _ceiling(where: str, text: str) -> list[Issue]:
    m = _CEILING.search(text)
    if m is None:
        return []
    stated = int(m.group(1).replace(",", ""))
    if stated == DEFAULT_DAILY_BUDGET:
        return []
    return [
        Issue(
            "error",
            where,
            "",
            "ceiling",
            f"states a daily ceiling of {stated:,} tokens; the runner's default is {DEFAULT_DAILY_BUDGET:,}",
        )
    ]


def _read_table(
    root: Path,
    where: str,
    columns: tuple[str, ...],
) -> tuple[str, dict[str, dict[str, str]], list[Issue]] | list[Issue]:
    p = root / where
    if not p.exists():
        return [Issue("error", where, "", "missing", "does not exist")]
    text = p.read_text(encoding="utf-8")
    parsed = loop_table(text, columns)
    if parsed is None:
        header = " | ".join(("Loop", *columns))
        return [Issue("error", where, "", "missing", f"has no `| {header} |` table")]
    rows, duplicates = parsed
    issues = [Issue("error", where, n, "duplicate", "is listed more than once") for n in duplicates]
    return text, rows, issues


def catalogue_issues(root: Path, specs: dict[str, LoopSpec], own: set[str]) -> tuple[list[Issue], list[str]]:
    """LOOP.md's `## Loops` table against the loops this checkout can run."""
    read = _read_table(root, CATALOGUE, CATALOGUE_COLUMNS)
    if isinstance(read, list):
        return read, []
    text, rows, issues = read
    unverified: list[str] = []

    for name, s in specs.items():
        if name not in rows:
            issues.append(
                Issue(
                    "error",
                    CATALOGUE,
                    name,
                    "missing",
                    f"runs ({s.autonomy}, {s.cadence}) but has no row in the catalogue",
                )
            )
    for name, row in rows.items():
        owner = row["owner"]
        s = specs.get(name)
        if s is None:
            if owner == "registry":
                issues.append(
                    Issue(
                        "error",
                        CATALOGUE,
                        name,
                        "orphan",
                        "is listed as a registry loop, but the registry has no such loop",
                    )
                )
            else:
                unverified.append(f"{CATALOGUE}: `{name}` ({owner} — not installed here)")
            continue
        if (owner == "registry") != (name in own):
            really = "the registry's" if name in own else "a tool's"
            issues.append(
                Issue("error", CATALOGUE, name, "owner", f"is listed as owned by {owner!r}, but it is {really}")
            )
        for kind, claimed, actual in (("cadence", row["cadence"], s.cadence), ("born", row["born"], s.autonomy)):
            if claimed != actual:
                issues.append(
                    Issue("error", CATALOGUE, name, kind, f"{kind} is {claimed!r} here and {actual!r} in the registry")
                )
        budget = _int(row["budget/run"])
        if budget != s.token_budget:
            issues.append(
                Issue(
                    "error",
                    CATALOGUE,
                    name,
                    "budget",
                    f"budget is {row['budget/run']!r} here and {s.token_budget:,} in the registry",
                )
            )
        writes = _WRITES.get(row["writes"].lower())
        if writes is None or writes != s.writes:
            issues.append(
                Issue(
                    "error",
                    CATALOGUE,
                    name,
                    "writes",
                    f"writes is {row['writes']!r} here, but the registry says the loop "
                    f"{'writes' if s.writes else 'does not write'} files",
                )
            )
    issues += _ceiling(CATALOGUE, text)
    return issues, unverified


def budget_issues(root: Path, specs: dict[str, LoopSpec]) -> tuple[list[Issue], list[str]]:
    """loop-budget.md's routing table against the budget and the routed model."""
    from pf.agents.base import AGENTS
    from pf.agents.models import UnknownModel
    from pf.agents.models import spec as model_spec

    read = _read_table(root, BUDGET, BUDGET_COLUMNS)
    if isinstance(read, list):
        return read, []
    text, rows, issues = read
    unverified: list[str] = []

    for name in specs:
        if name not in rows:
            issues.append(Issue("error", BUDGET, name, "missing", "runs but has no row in the budget table"))
    for name, row in rows.items():
        s = specs.get(name)
        if s is None:
            unverified.append(f"{BUDGET}: `{name}` (not a loop this checkout can load)")
            continue
        budget = _int(row["budget/run"])
        if budget != s.token_budget:
            issues.append(
                Issue(
                    "error",
                    BUDGET,
                    name,
                    "budget",
                    f"budget is {row['budget/run']!r} here and {s.token_budget:,} in the registry",
                )
            )
        cfg = AGENTS.get(s.agents[0]) if s.agents else None
        if cfg is None:
            if _int(row["model"]) != 0:  # "—" or empty: no model is called
                issues.append(
                    Issue(
                        "error", BUDGET, name, "model", f"model is {row['model']!r} here, but the loop calls no model"
                    )
                )
            continue
        if _model(row["model"]) != _model(cfg.model):
            issues.append(
                Issue(
                    "error",
                    BUDGET,
                    name,
                    "model",
                    f"model is {row['model']!r} here, but {cfg.name} routes to {cfg.model}",
                )
            )
        try:
            effort = cfg.effort if model_spec(cfg.model).supports_effort else "n/a"
        except UnknownModel:
            continue  # `pf models` reports an unknown model; this check is about the document
        if row["effort"] != effort:
            issues.append(
                Issue(
                    "error",
                    BUDGET,
                    name,
                    "effort",
                    f"effort is {row['effort']!r} here, but {cfg.name} sends {effort!r}",
                )
            )
    issues += _ceiling(BUDGET, text)
    return issues, unverified


def state_issues(root: Path, specs: dict[str, LoopSpec], *, now: datetime, max_age_days: int) -> list[Issue]:
    """Whether STATE.md is still being written, and whether it names what exists."""
    p = root / STATE
    if not p.exists():
        return [Issue("warn", STATE, "", "missing", "does not exist — no `pf loop run-all` has written it")]
    text = p.read_text(encoding="utf-8")
    out: list[Issue] = []

    m = _LAST_RUN.search(text)
    if m is None:
        out.append(Issue("warn", STATE, "", "stale", "has no `Last run:` line, so its age is unknown"))
    else:
        try:
            ts = datetime.fromisoformat(m.group(1))
        except ValueError:
            out.append(Issue("warn", STATE, "", "stale", f"`Last run: {m.group(1)}` is not a timestamp"))
        else:
            ts = ts if ts.tzinfo else ts.replace(tzinfo=UTC)
            age = now - ts
            if age > timedelta(days=max_age_days):
                out.append(
                    Issue(
                        "warn",
                        STATE,
                        "",
                        "stale",
                        f"was last written {age.days} days ago ({m.group(1)[:10]}): no "
                        "`pf loop run-all` has run since, so every finding on it is that "
                        "old and the spine reads like a quiet platform",
                    )
                )

    _, sections = _state_sections(text)
    for key in sections:
        scope = key.split(" · ")[0]
        group, _, project = scope.partition("/")
        if not (root / "groups" / group / "projects" / project).is_dir():
            out.append(
                Issue(
                    "warn",
                    STATE,
                    "",
                    "orphan",
                    f"has a section for {scope}, which no longer exists — its findings stay "
                    "on the spine until a run for that project clears them, and none will",
                )
            )

    inside = False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line.startswith("## Watch list")
            continue
        if not inside:
            continue
        if line.startswith("---"):
            break
        if line.startswith("- ") and line != "- (empty)":
            name = line[2:].split()[0].strip("`")
            if name not in specs:
                out.append(
                    Issue("warn", STATE, name, "orphan", "is on the watch list, but no loop by that name is registered")
                )
    return out


def check(root: Path, *, now: datetime | None = None, max_age_days: int = 7) -> Report:
    """Every restatement of the registry, against the registry."""
    from pf.loops.registry import SPECS, all_specs

    specs = all_specs()
    report = Report()
    report.issues += registry_issues(specs)
    issues, unverified = catalogue_issues(root, specs, set(SPECS))
    report.issues += issues
    report.unverified += unverified
    issues, unverified = budget_issues(root, specs)
    report.issues += issues
    report.unverified += unverified
    report.issues += state_issues(root, specs, now=now or datetime.now(UTC), max_age_days=max_age_days)
    return report
