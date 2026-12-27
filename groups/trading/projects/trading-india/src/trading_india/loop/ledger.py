"""The research ledger: append-only, hash-chained, committed.

Every trial the loop runs — every stage of every revision, passed or failed — is
one JSON line. Each record carries the SHA-256 of the record before it, so an
edited or deleted line breaks the chain and `verify()` (and CI, and the PR
report) says where.

Why it matters to the science, not just the audit: the Deflated Sharpe Ratio
needs the number of trials actually run. The ledger is that number. A desk that
forgets its failed tries overstates every success; this one cannot forget.

A model call that steers the research is in the chain too. `trace()` writes what
the model was asked before the call and what it answered after it, so the record
of a cycle says which trials a model chose, not only which ran.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from trading_india import catalog

GENESIS = "0" * 64
TRIAL_STAGES = ("V1", "V2sweep")


def _canonical(rec: dict[str, Any]) -> str:
    body = {k: v for k, v in rec.items() if k != "hash"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)


def _digest(rec: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(rec).encode()).hexdigest()


@dataclass
class Ledger:
    path: Path = field(default_factory=lambda: catalog.research_dir() / "ledger.jsonl")

    def records(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(ln) for ln in self.path.read_text(encoding="utf-8").splitlines()
                if ln.strip()]

    def head(self) -> str:
        recs = self.records()
        return recs[-1]["hash"] if recs else GENESIS

    def append(self, kind: str, **fields: Any) -> dict[str, Any]:
        recs = self.records()
        rec = {"seq": len(recs) + 1, "kind": kind,
               "at": fields.pop("at", None) or datetime.now(UTC).isoformat(timespec="seconds"),
               "prev": recs[-1]["hash"] if recs else GENESIS, **fields}
        rec["hash"] = _digest(rec)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
        return rec

    def verify(self) -> list[str]:
        """Every break in the chain, as a message. Empty means intact."""
        problems, prev = [], GENESIS
        for i, rec in enumerate(self.records(), start=1):
            if rec.get("seq") != i:
                problems.append(f"line {i}: seq {rec.get('seq')} out of order")
            if rec.get("prev") != prev:
                problems.append(f"line {i}: prev hash does not match line {i - 1}")
            if _digest(rec) != rec.get("hash"):
                problems.append(f"line {i}: content does not match its hash (edited?)")
            prev = rec.get("hash", "")
        return problems

    # ------------------------------------------------------------ queries --
    def trials(self, strategy_id: str | None = None) -> list[dict[str, Any]]:
        return [r for r in self.records() if r.get("kind") == "trial"
                and (strategy_id is None or r.get("strategy_id") == strategy_id)]

    def trial_sharpes(self, strategy_id: str | None = None) -> list[float]:
        """Per-period Sharpe of every distinct configuration tried (the DSR's N and variance).

        Only V1 baselines and V2 sweep points count: they are the configurations the
        desk actually tried. Later stages re-measure the chosen one and would
        double-count it.
        """
        out = []
        for r in self.trials(strategy_id):
            m = r.get("metrics", {})
            if r.get("stage") in TRIAL_STAGES and m.get("sharpe") is not None:
                out.append(float(m["sharpe"]) / (252 ** 0.5))
        return out

    def holdout_used(self, strategy_id: str, revision: int) -> bool:
        return any(r.get("stage") == "V6" and r.get("revision") == revision
                   for r in self.trials(strategy_id))

    def family_record(self) -> dict[str, tuple[int, int]]:
        """family -> (strategies that passed V6, strategies retired before or at V6)."""
        final: dict[tuple[str, int], tuple[str, str]] = {}
        for r in self.records():
            if r.get("kind") == "verdict":
                final[(r["strategy_id"], r["revision"])] = (r["family"], r["outcome"])
        out: dict[str, list[int]] = {}
        for fam, outcome in final.values():
            w = out.setdefault(fam, [0, 0])
            w[0 if outcome == "validated" else 1] += 1
        return {k: (v[0], v[1]) for k, v in out.items()}

    def lessons(self) -> list[dict[str, Any]]:
        return [r for r in self.records() if r.get("kind") == "lesson"]

    def trace(self, actor: str, model: str) -> Trace:
        """The record of one model call, written as it happens (see `Trace`)."""
        return Trace(self, actor, model)


@dataclass
class Trace:
    """One model call in the ledger. `request` is written before the call is sent and
    `response` once it returns or fails, so a call that never answers still leaves its
    request. The request is kept as its SHA-256 and size, not its text. The response names
    the request record it answers, and both go through `Ledger.append`, so the chain covers
    them like any trial."""
    ledger: Ledger
    actor: str
    model: str
    asked: str = ""                  # the hash of this call's request record

    def request(self, payload: str) -> dict[str, Any]:
        rec = self.ledger.append("model_request", actor=self.actor, model=self.model,
                                 sha256=hashlib.sha256(payload.encode()).hexdigest(), chars=len(payload))
        self.asked = rec["hash"]
        return rec

    def response(self, outcome: str, **fields: Any) -> dict[str, Any]:
        if not self.asked:
            raise RuntimeError("a model response needs its request in the ledger first")
        return self.ledger.append("model_response", actor=self.actor, model=self.model,
                                  request=self.asked, outcome=outcome, **fields)
