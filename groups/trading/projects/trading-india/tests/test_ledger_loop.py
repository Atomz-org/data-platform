import json

from trading_india.loop import stages
from trading_india.loop.ledger import Ledger
from trading_india.strategies.library import REGISTRY


def test_chain_detects_an_edit(tmp_path):
    led = Ledger(path=tmp_path / "ledger.jsonl")
    led.append("note", text="a")
    led.append("note", text="b")
    assert led.verify() == []
    lines = led.path.read_text().splitlines()
    rec = json.loads(lines[0])
    rec["text"] = "tampered"
    lines[0] = json.dumps(rec, sort_keys=True)
    led.path.write_text("\n".join(lines) + "\n")
    assert any("edited" in p for p in led.verify())


def test_a_strategy_runs_the_stages_and_the_holdout_is_used_once(panel, research_dir):
    led = Ledger(path=research_dir / "ledger.jsonl")
    spec = REGISTRY["low_vol"]
    outcome, _ = stages.run_stages(spec, panel, led)
    assert outcome in ("retired", "validated")
    kinds = [r["kind"] for r in led.records()]
    assert kinds[0] == "preregistration"
    assert "verdict" in kinds
    assert led.verify() == []
    assert (research_dir / "holdout.yaml").exists()
    sealed = (research_dir / "holdout.yaml").read_text()
    stages.sealed_holdout(panel)
    assert (research_dir / "holdout.yaml").read_text() == sealed   # sealed once
    if outcome == "validated":
        again, _ = stages.run_stages(spec, panel, led)
        assert again == "blocked"                                    # hold-out never reused
