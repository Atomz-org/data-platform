"""What each loop has done for what it cost, from the ledger.

loop-engineering's `loop-metrics` (vendor/loop-engineering/tools/loop-metrics)
is a token and ROI dashboard over a run log. The ledger here already records
every field it needs — outcome, findings, proposals, tokens, duration, level —
so this is a fold over `pf.loops.runner.Ledger`, not a second log.

Outcomes are classified with `pf.loops.levels`'s own sets, so "clean" and
"failed" mean what they mean for promotion — a dashboard that disagreed with
the ladder about what counts would be arguing with the evidence it summarises.
A run that queued a proposal is neither until a person judges it: the ladder
counts it once accepted, and so does the ROI here.

Three kinds of ledger row are not executions of the loop's body and are kept
apart, because folding them in flatters or slanders the loop:

* `paused` — the family is not active; nothing ran.
* `circuit_open` — the breaker refused the run; the loop's failure is
  already counted in the runs that tripped it.
* bookkeeping a person wrote — `accepted`, `reverted`, and the `noop` that
  `pf loop reset` appends. They are judgements about earlier runs, and they
  are exactly what the ROI is computed from.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from pf.loops.levels import CLEAN, DIRTY

#: Outcomes a person writes about an earlier run, not runs of the body.
BOOKKEEPING = frozenset({"accepted", "reverted"})


@dataclass
class LoopMetrics:
    loop: str
    executions: int = 0  # the body ran
    clean: int = 0  # executions whose outcome `pf.loops.levels` counts as clean
    pending: int = 0  # executions that queued a proposal nobody has judged yet
    failed: int = 0  # executions it counts as dirty
    refused: int = 0  # the breaker said no
    paused: int = 0  # the family was not active
    resets: int = 0  # `pf loop reset`
    findings: int = 0
    proposals: int = 0  # proposals the runs queued
    accepted: int = 0
    reverted: int = 0
    tokens: int = 0
    duration_ms: int = 0
    usd: float = 0.0  # tokens priced at the loop's routed model (estimated)
    last_run: str = ""

    @property
    def success_rate(self) -> float | None:
        """The share of executions that ran without failing."""
        return (self.executions - self.failed) / self.executions if self.executions else None

    @property
    def tokens_per_run(self) -> float | None:
        return self.tokens / self.executions if self.executions else None

    @property
    def tokens_per_finding(self) -> float | None:
        return self.tokens / self.findings if self.findings else None

    @property
    def tokens_per_accepted(self) -> float | None:
        """The ROI: tokens spent for each proposal a person accepted. None until
        one has been — a loop that spends and lands nothing has no return yet,
        which is not the same as an infinite one."""
        return self.tokens / self.accepted if self.accepted else None

    def to_dict(self) -> dict[str, Any]:
        out = asdict(self)
        out.update(
            success_rate=self.success_rate,
            tokens_per_run=self.tokens_per_run,
            tokens_per_finding=self.tokens_per_finding,
            tokens_per_accepted=self.tokens_per_accepted,
        )
        return out


def _started(entry: dict[str, Any]) -> datetime | None:
    try:
        ts = datetime.fromisoformat(str(entry.get("started_at", "")))
    except ValueError:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=UTC)


def _is_reset(entry: dict[str, Any]) -> bool:
    return entry.get("outcome") == "noop" and str(entry.get("message", "")).startswith("manual reset")


def fold(
    entries: list[dict[str, Any]], *, since: datetime | None = None, prices: dict[str, float] | None = None
) -> dict[str, LoopMetrics]:
    """Ledger rows → one `LoopMetrics` per loop, in first-seen order.

    `prices` maps a loop to its estimated USD per token; a loop not in it is
    counted at zero, which is right for the loops that call no model.
    """
    prices = prices or {}
    out: dict[str, LoopMetrics] = {}
    for e in entries:
        ts = _started(e)
        if since is not None and (ts is None or ts < since):
            continue
        name = str(e.get("loop", ""))
        m = out.setdefault(name, LoopMetrics(loop=name))
        outcome = e.get("outcome", "")
        if outcome == "paused":
            m.paused += 1
            continue
        if outcome == "circuit_open":
            m.refused += 1
            continue
        if _is_reset(e):
            m.resets += 1
            continue
        if outcome in BOOKKEEPING:
            m.accepted += outcome == "accepted"
            m.reverted += outcome == "reverted"
            continue
        m.executions += 1
        m.clean += outcome in CLEAN
        m.pending += outcome == "proposed"
        m.failed += outcome in DIRTY
        m.findings += len(e.get("findings") or [])
        m.proposals += len(e.get("proposals") or [])
        tokens = int(e.get("tokens_used") or 0)
        m.tokens += tokens
        m.usd += tokens * prices.get(name, 0.0)
        m.duration_ms += int(e.get("duration_ms") or 0)
        m.last_run = max(m.last_run, str(e.get("started_at", "")))
    return out


def loop_prices() -> dict[str, float]:
    """Each loop's estimated USD per token, from its routed model."""
    from pf.agents.base import AGENTS
    from pf.loops.cost import usd_per_token
    from pf.loops.registry import all_specs

    out: dict[str, float] = {}
    for name, s in all_specs().items():
        cfg = AGENTS.get(s.agents[0]) if s.agents else None
        if cfg is not None:
            out[name] = usd_per_token(cfg.model)
    return out


def collect(
    root: Path, *, group: str = "", project: str = "", days: int = 30, now: datetime | None = None
) -> dict[str, LoopMetrics]:
    """The fold over one family's ledger, or every family's, for the last `days`."""
    from pf.loops.runner import Ledger, all_entries

    entries = Ledger(root, group).read() if group else all_entries(root)
    if project:
        entries = [e for e in entries if e.get("project") == project]
    since = (now or datetime.now(UTC)) - timedelta(days=days)
    return fold(entries, since=since, prices=loop_prices())
