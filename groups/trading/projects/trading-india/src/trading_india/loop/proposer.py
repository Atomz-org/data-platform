"""What to research next — learned from everything the desk has tried.

Two proposers with one output shape:

* **Thompson sampling** (default, deterministic for a given ledger): each
  strategy family has a Beta(1 + validated, 1 + retired) posterior from the
  ledger; families are sampled and their not-yet-evaluated strategies come
  first. A family that keeps failing gets tried less, never banned. This is the
  loop's self-improvement, and it needs no model and no network.
* **Claude** (`TST_PROPOSER=claude`, with the `llm` extra and Anthropic
  credentials): reads the leaderboard, the lessons and the unimplemented
  published cards, and returns a ranking plus *leads* — card-grounded ideas with
  a falsification test. Leads are written to `research/<mode>/leads.md` for a human or
  a coding agent to build; at autonomy L1 the loop never writes strategy code.
  Any failure of this path falls back to Thompson sampling, loudly.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime

import numpy as np

from trading_india import catalog
from trading_india.loop.ledger import Ledger
from trading_india.strategies.base import StrategySpec

log = logging.getLogger(__name__)

MODEL = "claude-opus-5-5"


@dataclass
class Proposal:
    strategies: list[str]
    leads: list[dict] = field(default_factory=list)
    source: str = "thompson"
    notes: str = ""


def evaluated(ledger: Ledger) -> set[tuple[str, int]]:
    return {(r["strategy_id"], r["revision"]) for r in ledger.records() if r.get("kind") == "verdict"}


def thompson(registry: dict[str, StrategySpec], ledger: Ledger, k: int,
             seed: int | None = None) -> Proposal:
    done = evaluated(ledger)
    pending = [s for s in registry.values() if (s.strategy_id, s.revision) not in done]
    if not pending:
        return Proposal([], notes="every registered strategy revision has a verdict; "
                                  "the next step is a new lead (research/<mode>/leads.md)")
    record = ledger.family_record()
    rng = np.random.default_rng(seed if seed is not None else len(ledger.records()))
    draws = {fam: rng.beta(1 + w, 1 + losses) for fam, (w, losses)
             in {s.family: record.get(s.family, (0, 0)) for s in pending}.items()}
    ranked = sorted(pending, key=lambda s: (-draws[s.family], s.strategy_id))
    return Proposal([s.strategy_id for s in ranked[:k]],
                    notes="family posteriors: " + ", ".join(
                        f"{f}={v:.2f}" for f, v in sorted(draws.items(), key=lambda kv: -kv[1])))


def unimplemented_cards(registry: dict[str, StrategySpec]) -> list[dict]:
    from trading_india.sources.strategy_library import cards_root, parse_card

    root = cards_root()
    if not root.is_dir():
        return []
    have = {s.card_id for s in registry.values() if s.card_id}
    out = []
    for path in sorted(root.glob("*/*.md")):
        row = parse_card(path, root)
        if row and row["card_id"] not in have and row["asset_class"] in ("equities", "multi-asset"):
            out.append({"card_id": row["card_id"], "title": row["title"],
                        "tagline": row["tagline"], "data_needed": row["data_needed"][:200]})
    return out


SCHEMA = {
    "type": "object",
    "properties": {
        "strategies": {"type": "array", "items": {"type": "string"}},
        "leads": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "card_id": {"type": "string"},
                    "mechanism": {"type": "string"},
                    "rules": {"type": "string"},
                    "features_needed": {"type": "array", "items": {"type": "string"}},
                    "falsification": {"type": "string"},
                },
                "required": ["card_id", "mechanism", "rules", "features_needed", "falsification"],
                "additionalProperties": False,
            },
        },
        "notes": {"type": "string"},
    },
    "required": ["strategies", "leads", "notes"],
    "additionalProperties": False,
}

SYSTEM = """You are the head of research on a systematic NSE equity desk.
You rank which already-implemented strategies the validation loop should run next,
and you propose leads: ideas grounded in a published strategy card that the desk has
not implemented, each with an economic mechanism and a test that would falsify it.

Rules the desk will not bend:
- Research, not mining: every lead names its mechanism. No indicator brute force.
- Daily bars only (open, high, low, close, volume) for 30 NIFTY 50 names and the
  NIFTY 50 / NIFTY BANK / India VIX indices. No fundamentals, no intraday, no options.
- NSE cash equity cannot be shorted overnight; a long-short lead must say it needs F&O.
- Costs are about 0.32% per round trip; fast strategies must clear that.
- Only rank strategy ids from the list you are given. Propose at most 3 leads."""


def claude(registry: dict[str, StrategySpec], ledger: Ledger, k: int,
           leaderboard: list[dict]) -> Proposal:
    import anthropic
    from pydantic import BaseModel

    class Lead(BaseModel):
        card_id: str
        mechanism: str
        rules: str
        features_needed: list[str]
        falsification: str

    class Out(BaseModel):
        strategies: list[str]
        leads: list[Lead]
        notes: str

    base = thompson(registry, ledger, k=len(registry))
    context = {
        "candidates": base.strategies,
        "family_record": {f: {"validated": w, "retired": r}
                          for f, (w, r) in ledger.family_record().items()},
        "lessons": [x["text"] for x in ledger.lessons()][-20:],
        "leaderboard": leaderboard[:15],
        "unimplemented_cards": unimplemented_cards(registry)[:30],
        "slots": k,
    }
    payload = ("Desk state as JSON. Rank up to `slots` candidates and propose leads.\n\n"
               + json.dumps(context, sort_keys=True, default=str))
    client = anthropic.Anthropic()
    # The call is in the ledger before it is sent and after it answers or fails: the proposal
    # steers which strategies get tested, so it belongs in the same chain as the trials.
    tr = ledger.trace("proposer", MODEL)
    tr.request(payload)
    try:
        resp = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=SYSTEM,
            output_config={"effort": "high",
                           "format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{"role": "user", "content": payload}],
        )
        if resp.stop_reason == "refusal":
            raise RuntimeError(f"proposer declined: {getattr(resp.stop_details, 'category', None)}")
        text = next(b.text for b in resp.content if b.type == "text")
        out = Out.model_validate_json(text)
    except Exception as exc:
        tr.response("failed", error=f"{type(exc).__name__}: {exc}"[:300])
        raise
    allowed = set(base.strategies)
    ranked = [s for s in out.strategies if s in allowed][:k]
    ranked += [s for s in base.strategies if s not in ranked][: max(0, k - len(ranked))]
    usage = getattr(resp, "usage", None)
    tr.response("ok", stop_reason=resp.stop_reason, served=getattr(resp, "model", MODEL),
                strategies=ranked, leads=[lead.card_id for lead in out.leads[:3]],
                input_tokens=getattr(usage, "input_tokens", None),
                output_tokens=getattr(usage, "output_tokens", None))
    return Proposal(ranked, [lead.model_dump() for lead in out.leads[:3]], "claude", out.notes)


def propose(registry: dict[str, StrategySpec], ledger: Ledger, k: int = 3,
            leaderboard: list[dict] | None = None) -> Proposal:
    if os.environ.get("TST_PROPOSER", "thompson").lower() == "claude":
        try:
            return claude(registry, ledger, k, leaderboard or [])
        except Exception as exc:  # noqa: BLE001 - any failure falls back, loudly
            log.warning("Claude proposer unavailable (%s: %s); using Thompson sampling",
                        type(exc).__name__, exc)
    return thompson(registry, ledger, k)


def write_leads(p: Proposal) -> None:
    if not p.leads:
        return
    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
    lines = [f"\n## {stamp} — {p.source}\n"]
    for lead in p.leads:
        lines += [f"### `{lead['card_id']}`", f"- **Mechanism:** {lead['mechanism']}",
                  f"- **Rules:** {lead['rules']}",
                  f"- **Features needed:** {', '.join(lead['features_needed']) or '—'}",
                  f"- **Falsified if:** {lead['falsification']}", ""]
    leads = catalog.research_dir() / "leads.md"
    leads.parent.mkdir(parents=True, exist_ok=True)
    if not leads.exists():
        leads.write_text("# Research leads\n\nIdeas the proposer found in published cards the "
                         "desk has not built. A lead becomes a strategy only through a reviewed "
                         "PR that adds it to `strategies/library.py` (the `add-strategy` skill).\n",
                         encoding="utf-8")
    with leads.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
