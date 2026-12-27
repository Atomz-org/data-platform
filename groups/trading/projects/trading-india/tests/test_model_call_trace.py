"""A model call that steers the research is written into the ledger: its request before it is
sent, its response once it answers or fails.

The last test is data-platform's own rule (platform/tests/gate/test_governance_scan_config.py
there), applied to this project so it fails here before it fails there: a module that imports a
model SDK must also write the audit record.
"""

from __future__ import annotations

import io
import json
import re
import sys
import tokenize
import types
from pathlib import Path

import pytest
from trading_india.loop import proposer
from trading_india.loop.ledger import Ledger
from trading_india.strategies import library

SRC = Path(__file__).resolve().parents[1] / "src"

# data-platform's test for "this file calls a model" (the ASQAV scanner's own pattern)
AGENT_IMPORT = re.compile(
    r"^\s*(?:import\s+(?:langchain|crewai|openai|anthropic|autogen|google\.generativeai|smolagents|llama_index|"
    r"haystack|semantic_kernel|dspy|pydantic_ai))|^\s*(?:from\s+(?:langchain|crewai|openai|anthropic|autogen|"
    r"google\.generativeai|smolagents|llama_index|haystack|semantic_kernel|dspy|pydantic_ai)[\s.])", re.M)
# ...and what it accepts as the audit record (its .asqav.json `auditTrail`)
AUDIT = (r"\btrace\.(get|start|decision)\(", r"\btr\.(intent|request|response|decision|execution)\(",
         r"\bprovenance\.action\(")


def fake_anthropic(monkeypatch, create):
    mod = types.ModuleType("anthropic")

    class Anthropic:
        def __init__(self):
            self.beta = types.SimpleNamespace(messages=types.SimpleNamespace(create=create))

    mod.Anthropic = Anthropic
    monkeypatch.setitem(sys.modules, "anthropic", mod)


def answer(strategies, stop="end_turn"):
    body = {"strategies": strategies, "leads": [], "notes": "from the fake"}
    return types.SimpleNamespace(
        stop_reason=stop, stop_details=types.SimpleNamespace(category="cyber"), model=proposer.MODEL,
        content=[types.SimpleNamespace(type="text", text=json.dumps(body))],
        usage=types.SimpleNamespace(input_tokens=120, output_tokens=40))


def test_a_proposal_writes_its_request_then_its_response(tmp_path, monkeypatch):
    ledger = Ledger(tmp_path / "ledger.jsonl")
    sent = []
    first = sorted(library.REGISTRY)[0]

    def create(**kw):
        assert [r["kind"] for r in ledger.records()] == ["model_request"], "recorded before it is sent"
        sent.append(kw["messages"][0]["content"])
        return answer([first])

    fake_anthropic(monkeypatch, create)
    prop = proposer.claude(library.REGISTRY, ledger, k=2, leaderboard=[])
    req, resp = ledger.records()
    assert prop.source == "claude" and prop.strategies[0] == first
    assert req["kind"] == "model_request" and req["actor"] == "proposer" and req["model"] == proposer.MODEL
    assert req["chars"] == len(sent[0]) and len(req["sha256"]) == 64, "the request's digest, not its text"
    assert "Desk state" not in json.dumps(req)
    assert resp["kind"] == "model_response" and resp["request"] == req["hash"] and resp["outcome"] == "ok"
    assert resp["strategies"] == prop.strategies and resp["input_tokens"] == 120
    assert ledger.verify() == [], "both records sit in the hash chain"


def test_a_refused_or_failed_call_still_leaves_its_record(tmp_path, monkeypatch):
    ledger = Ledger(tmp_path / "ledger.jsonl")
    fake_anthropic(monkeypatch, lambda **kw: answer([], stop="refusal"))
    with pytest.raises(RuntimeError, match="declined"):
        proposer.claude(library.REGISTRY, ledger, k=2, leaderboard=[])
    req, resp = ledger.records()
    assert resp["request"] == req["hash"] and resp["outcome"] == "failed" and "cyber" in resp["error"]
    # propose() falls back to Thompson sampling, and the failed call stays on record
    monkeypatch.setenv("TST_PROPOSER", "claude")
    assert proposer.propose(library.REGISTRY, ledger, k=2).source == "thompson"
    assert [r["kind"] for r in ledger.records()][-2:] == ["model_request", "model_response"]


def _code_only(text: str) -> str:
    lines = text.splitlines(keepends=True)
    for t in tokenize.generate_tokens(io.StringIO(text).readline):
        if t.type in (tokenize.COMMENT, tokenize.STRING):
            (r0, c0), (r1, c1) = t.start, t.end
            for r in range(r0, r1 + 1):
                line = lines[r - 1]
                a, b = (c0 if r == r0 else 0), (c1 if r == r1 else len(line.rstrip("\n")))
                lines[r - 1] = line[:a] + " " * (b - a) + line[b:]
    return "".join(lines)


def test_every_module_that_calls_a_model_writes_the_audit_record():
    missing = []
    for path in sorted(SRC.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        if AGENT_IMPORT.search(text) and not any(re.search(p, _code_only(text)) for p in AUDIT):
            missing.append(path.relative_to(SRC).as_posix())
    assert not missing, f"model SDK used without writing the audit record: {missing}"
