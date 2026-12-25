"""What a family's loops will cost before they run, and what they did cost.

loop-engineering's `loop-cost` (vendor/loop-engineering/tools/loop-cost)
estimates tokens and dollars per pattern from a cadence, a readiness level and
a guessed per-tool rate. Here every one of those inputs is already recorded,
so the estimate reads them instead of guessing: the cadence and per-run budget
are the group's resolved `LoopSpec` (its `loops.yaml` applied), the model is
the routed agent's (`LoopSpec.agents` → `pf.agents.base.AGENTS`), the price is
`pf.agents.models`, the projects are on disk and the daily ceiling is the
group manifest's. Two things are still assumed, and the report says so: how
often an event-driven loop fires, and how a run's tokens split between input
and output.

The projection is a **ceiling**, not a forecast — every scheduled run spends
its whole budget — because that is the number the circuit breaker compares
spend against. A ceiling above the family's daily budget means the breaker
opens on spend part-way through the day, and every loop scheduled after that
point is refused for a reason that has nothing to do with it. From the
schedule's side that looks like loops that simply did not run.

The ledger's own spend over a recent window is reported beside the ceiling,
so a family can see how much of its headroom it actually uses.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

#: A run's tokens are mostly prompt — the cached prefix, findings, lineage —
#: and every routed step returns a small typed schema. An assumption, and a
#: parameter, not a measurement: `pf models` and `agent_runs` hold the real
#: split for a family that wants it.
DEFAULT_INPUT_SHARE = 0.8
#: How often an event-driven loop ("on dbt failure", "pre-commit") is assumed
#: to fire per project per day when the caller does not say.
DEFAULT_EVENTS_PER_DAY = 1.0

_EVERY = re.compile(r"^every\s+(\d+(?:\.\d+)?)\s*(m|min|mins|minutes?|h|hrs?|hours?|d|days?)\b")
_NAMED = (("hourly", 24.0), ("daily", 1.0), ("nightly", 1.0), ("weekly", 1 / 7), ("monthly", 1 / 30))
_PER_DAY = {"m": 1440.0, "h": 24.0, "d": 1.0}


def runs_per_day(cadence: str) -> float | None:
    """Scheduled runs a day, read from the cadence a person wrote; None when
    the loop fires on an event rather than a clock.

    The grammar is the one LOOP.md and group overrides already use — `every
    2h`, `daily`, `daily, after the close (weekdays)` — read from the front, so
    a qualifier after the schedule does not change it.
    """
    c = cadence.strip().lower()
    m = _EVERY.match(c)
    if m:
        n = float(m.group(1))
        return _PER_DAY[m.group(2)[0]] / n if n else None
    for word, per_day in _NAMED:
        if c.startswith(word):
            return per_day
    return None


def usd_per_token(model: str, input_share: float = DEFAULT_INPUT_SHARE) -> float:
    """The blended price of one token on `model`, uncached.

    An unknown model is priced at Opus rates, as `pf.obs.estimate_cost` does:
    over-reporting a cost is the safe failure.
    """
    from pf.agents.models import UnknownModel, spec

    try:
        s = spec(model)
    except UnknownModel:
        s = spec("claude-opus-5")
    return (input_share * s.usd_in + (1 - input_share) * s.usd_out) / 1_000_000


@dataclass
class LoopCost:
    loop: str
    cadence: str
    model: str  # "" when the loop calls no model
    runs_per_day: float
    assumed: bool  # event-driven: runs_per_day is the caller's assumption
    units: int  # projects it runs for; 1 for a group- or platform-scoped loop
    token_budget: int
    tokens_per_day: int  # ceiling
    usd_per_day: float  # ceiling
    actual_tokens_per_day: float  # the ledger's mean over the window


@dataclass
class GroupCost:
    group: str
    lifecycle: str
    runs_loops: bool
    projects: int
    daily_budget: int  # 0 means no ceiling — the breaker reads it that way
    window_days: int
    loops: list[LoopCost] = field(default_factory=list)

    @property
    def tokens_per_day(self) -> int:
        return sum(lc.tokens_per_day for lc in self.loops)

    @property
    def usd_per_day(self) -> float:
        return sum(lc.usd_per_day for lc in self.loops)

    @property
    def actual_tokens_per_day(self) -> float:
        return sum(lc.actual_tokens_per_day for lc in self.loops)

    @property
    def over_budget(self) -> bool:
        return bool(self.daily_budget) and self.tokens_per_day > self.daily_budget

    @property
    def hours_until_breaker(self) -> float | None:
        """How far into the day the breaker opens if spend is spread evenly; None
        when the ceiling fits."""
        if not self.over_budget:
            return None
        return 24.0 * self.daily_budget / self.tokens_per_day

    def to_dict(self) -> dict[str, Any]:
        out = asdict(self)
        out.update(
            tokens_per_day=self.tokens_per_day,
            usd_per_day=round(self.usd_per_day, 4),
            actual_tokens_per_day=round(self.actual_tokens_per_day, 1),
            over_budget=self.over_budget,
            hours_until_breaker=self.hours_until_breaker,
        )
        return out


def _started(entry: dict[str, Any]) -> datetime | None:
    try:
        ts = datetime.fromisoformat(str(entry.get("started_at", "")))
    except ValueError:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=UTC)


def estimate(
    root: Path,
    *,
    group: str = "",
    events_per_day: float = DEFAULT_EVENTS_PER_DAY,
    input_share: float = DEFAULT_INPUT_SHARE,
    window_days: int = 7,
    now: datetime | None = None,
) -> list[GroupCost]:
    """One `GroupCost` per family (or the one named), every loop it has on.

    Raises `pf.loops.config.LoopConfigError` for a loops.yaml that does not
    parse: a family whose overrides cannot be read cannot be priced either.
    """
    from pf import groups as groups_mod
    from pf.agents.base import AGENTS
    from pf.loops import config as loop_config
    from pf.loops.runner import DEFAULT_DAILY_BUDGET, Ledger

    now = now or datetime.now(UTC)
    since = now - timedelta(days=window_days)
    out: list[GroupCost] = []
    for g in [group] if group else groups_mod.group_names(root):
        try:
            manifest = groups_mod.load(root, g)
        except groups_mod.GroupError:
            manifest = None  # legacy: the runner lets an unmanaged group run
        projects = len(groups_mod.projects_in(root, g))
        cost = GroupCost(
            group=g,
            lifecycle=manifest.lifecycle if manifest else "unmanaged",
            runs_loops=manifest.runs_loops if manifest else True,
            projects=projects,
            daily_budget=groups_mod.budget_for(root, g, DEFAULT_DAILY_BUDGET),
            window_days=window_days,
        )
        recent = [e for e in Ledger(root, g).read() if (ts := _started(e)) is not None and ts >= since]
        for name, s in loop_config.resolve(root, g).items():
            per_day = runs_per_day(s.cadence)
            assumed = per_day is None
            per_day = events_per_day if per_day is None else per_day
            units = projects if s.scope == "project" else 1
            tokens = round(per_day * units * s.token_budget)
            cfg = AGENTS.get(s.agents[0]) if s.agents else None
            model = cfg.model if cfg else ""
            spent = sum(int(e.get("tokens_used") or 0) for e in recent if e.get("loop") == name)
            cost.loops.append(
                LoopCost(
                    loop=name,
                    cadence=s.cadence,
                    model=model,
                    runs_per_day=per_day,
                    assumed=assumed,
                    units=units,
                    token_budget=s.token_budget,
                    tokens_per_day=tokens,
                    usd_per_day=tokens * usd_per_token(model, input_share) if model else 0.0,
                    actual_tokens_per_day=spent / window_days if window_days else 0.0,
                )
            )
        out.append(cost)
    return out
