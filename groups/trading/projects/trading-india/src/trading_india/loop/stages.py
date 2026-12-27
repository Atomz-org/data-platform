"""One strategy revision through the validation stages, criteria first.

The stages follow the vendored ath-quant-desk design (docs/design.md §4), run
here on this repo's own engine instead of a platform's:

| stage | what it asks | fails when |
|---|---|---|
| R  | is the idea pre-registered? | no hypothesis, mechanism or reference |
| B  | does it build and trade? | no trades, weights invalid |
| V1 | baseline on the development window, net of NSE costs | below `pass_bar` |
| V2 | sweep the declared grid once; is the pick on a plateau? | cliff, or unstable neighbourhood |
| V3 | robustness: double costs, bootstrap, blocks | edge does not survive |
| V4 | walk-forward re-selection | never fails; sets warnings |
| V5 | selection bias: DSR over every ledger trial, PBO over the sweep | below the luck line |
| V6 | the sealed hold-out, once | below `pass_bar`; retired, never retuned |

Criteria come from `gate.yaml` (`research:` block) and are written into the card
and hashed into the ledger **before** any stage runs. A verdict is a function of
those criteria and the numbers; nothing re-decides it afterwards.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from trading_india import catalog
from trading_india.backtest import costs as cost_mod
from trading_india.backtest import engine, metrics, validation
from trading_india.loop.ledger import Ledger
from trading_india.science.panel import MarketPanel
from trading_india.strategies.base import StrategySpec

GATE_FILE = catalog.REPO_ROOT / "gate.yaml"
def _holdout_file() -> Path:
    return catalog.research_dir() / "holdout.yaml"


def _cards_dir() -> Path:
    return catalog.research_dir() / "cards"


def criteria() -> dict[str, Any]:
    return yaml.safe_load(GATE_FILE.read_text(encoding="utf-8"))["research"]


def sealed_holdout(panel: MarketPanel) -> validation.Windows:
    """The hold-out boundary: decided once, committed, never moved (the gate enforces it)."""
    c = criteria()
    holdout_file = _holdout_file()
    if holdout_file.exists():
        start = yaml.safe_load(holdout_file.read_text(encoding="utf-8"))["holdout_start"]
        return validation.split_windows(panel.dates, holdout_start=date.fromisoformat(str(start)))
    w = validation.split_windows(panel.dates, holdout_frac=c["holdout_fraction"])
    holdout_file.parent.mkdir(parents=True, exist_ok=True)
    holdout_file.write_text(yaml.safe_dump({
        "holdout_start": w.holdout_start.isoformat(),
        "decided_on": date.today().isoformat(),
        "data_mode": panel.data_mode,
        "rule": f"most recent {int(c['holdout_fraction'] * 100)}% of sessions; sealed. "
                "Editing this file is denied by gate.yaml.",
    }, sort_keys=False), encoding="utf-8")
    return w


@dataclass
class StageResult:
    stage: str
    verdict: str                       # pass | fail | warn
    metrics: dict[str, Any] = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)
    params: dict[str, Any] = field(default_factory=dict)
    window: str = "development"


@dataclass
class Run:
    spec: StrategySpec
    panel: MarketPanel
    windows: validation.Windows
    ledger: Ledger
    results: list[StageResult] = field(default_factory=list)
    chosen: dict[str, Any] = field(default_factory=dict)
    dev_returns: pd.Series | None = None

    # ------------------------------------------------------------ helpers --
    @property
    def product(self) -> str:
        """Long-short ideas trade stock futures; everything else is cash delivery."""
        return "futures" if self.spec.requires_fno else "delivery"

    def backtest(self, params: dict, cm: cost_mod.CostModel | None = None) -> engine.BacktestResult:
        w = self.spec.target_weights(self.panel, params)
        return engine.run(w, self.panel.open, self.panel.close,
                          cm or cost_mod.load(self.product), long_only=not self.spec.requires_fno)

    def dev(self, s: pd.Series) -> pd.Series:
        return validation.window(s, self.windows.dev_start, self.windows.dev_end)

    def record(self, res: StageResult, trial_ix: int = 0) -> None:
        self.results.append(res)
        win = (self.windows.holdout_start, self.windows.holdout_end) if res.window == "holdout" \
            else (self.windows.dev_start, self.windows.dev_end)
        tid = f"{self.spec.strategy_id}-r{self.spec.revision}-{res.stage}-{trial_ix}"
        self.ledger.append("trial", trial_id=tid, strategy_id=self.spec.strategy_id,
                           family=self.spec.family, revision=self.spec.revision,
                           stage=res.stage, verdict=res.verdict, window=res.window,
                           window_start=win[0].isoformat(), window_end=win[1].isoformat(),
                           params=res.params, metrics=_jsonable(res.metrics),
                           reasons=res.reasons, data_mode=self.panel.data_mode,
                           spec_hash=self.spec.spec_hash)


def _jsonable(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, (np.floating, float)):
            out[k] = None if not np.isfinite(v) else round(float(v), 6)
        elif isinstance(v, (np.integer, int)):
            out[k] = int(v)
        elif isinstance(v, (list, tuple)):
            out[k] = list(v)
        else:
            out[k] = v
    return out


# ------------------------------------------------------------------ card ----
def write_card(spec: StrategySpec, crit: dict[str, Any], windows: validation.Windows) -> str:
    """Pre-register the card. Returns the criteria hash recorded in the ledger."""
    block = {"strategy_id": spec.strategy_id, "revision": spec.revision,
             "spec_hash": spec.spec_hash, "criteria": crit,
             "development": [windows.dev_start.isoformat(), windows.dev_end.isoformat()],
             "holdout": [windows.holdout_start.isoformat(), windows.holdout_end.isoformat()]}
    blob = json.dumps(block, sort_keys=True, default=str)
    h = hashlib.sha256(blob.encode()).hexdigest()
    path = _cards_dir() / spec.strategy_id / f"rev-{spec.revision}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    card = [f"# {spec.title} — revision {spec.revision}", "",
            f"- **Strategy:** `{spec.strategy_id}` · family `{spec.family}` · rebalance `{spec.rebalance}`"
            f"{' · **requires F&O (research only)**' if spec.requires_fno else ''}",
            f"- **Hypothesis:** {spec.hypothesis}",
            f"- **Mechanism:** {spec.rationale}",
            f"- **Reference:** {spec.reference}",
            f"- **Card:** `vendor/awesome-claude-trading/strategies/{spec.card_id}.md`"
            if spec.card_id else "- **Card:** none (desk-originated)",
            f"- **Defaults (V1):** `{json.dumps(spec.params, sort_keys=True)}`",
            f"- **Sweep (V2), fixed before any run:** `{json.dumps(spec.param_grid, sort_keys=True)}`",
            f"- **Features:** {', '.join(f'`{f}`' for f in spec.features)}", "",
            "## Pre-registered criteria", "",
            f"Written before any stage ran. SHA-256 `{h}` is in the ledger; a changed "
            "criterion is a new revision, never an edit.", "",
            "```json", json.dumps(block, indent=2, sort_keys=True, default=str), "```", "",
            "## Results", "", "_Appended by the loop, stage by stage._", ""]
    path.write_text("\n".join(card), encoding="utf-8")
    return h


def append_results(spec: StrategySpec, results: list[StageResult], outcome: str) -> Path:
    path = _cards_dir() / spec.strategy_id / f"rev-{spec.revision}.md"
    lines = ["| stage | verdict | key numbers | reasons |", "|---|---|---|---|"]
    keys = ("sharpe", "deflated_sharpe", "pbo", "max_drawdown", "calmar", "trades",
            "stability", "oos_sharpe", "bootstrap_p05_sharpe")
    for r in results:
        nums = ", ".join(f"{k}={r.metrics[k]:.3g}" if isinstance(r.metrics.get(k), float)
                         else f"{k}={r.metrics[k]}" for k in keys if k in r.metrics)
        lines.append(f"| {r.stage} | {r.verdict} | {nums} | {'; '.join(r.reasons) or '—'} |")
    lines += ["", f"**Outcome: {outcome}.**", ""]
    with path.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return path


# ---------------------------------------------------------------- stages ----
def run_stages(spec: StrategySpec, panel: MarketPanel, ledger: Ledger) -> tuple[str, Run]:
    """Run R..V6. Returns (outcome, run). Outcome: validated | retired | blocked."""
    crit = criteria()
    windows = sealed_holdout(panel)
    run = Run(spec, panel, windows, ledger)
    bar = crit["pass_bar"]

    # R — pre-registration
    h = write_card(spec, crit, windows)
    ledger.append("preregistration", strategy_id=spec.strategy_id, revision=spec.revision,
                  family=spec.family, spec_hash=spec.spec_hash, criteria_hash=h)
    missing = [k for k in ("hypothesis", "rationale", "reference") if not getattr(spec, k)]
    run.record(StageResult("R", "fail" if missing else "pass",
                           reasons=[f"missing {m}" for m in missing], params=spec.params))
    if missing:
        return _finish(run, "retired")
    if ledger.holdout_used(spec.strategy_id, spec.revision):
        run.record(StageResult("B", "fail", reasons=["hold-out already used for this revision: "
                                                     "a new idea needs a new revision"]))
        return _finish(run, "blocked")

    # B — build and smoke
    base = run.backtest(spec.params)
    dev_r = run.dev(base.returns)
    trades_dev = int((run.dev(base.turnover) > 0).sum())
    b_ok = trades_dev >= crit["min_trades"] and np.isfinite(dev_r).all()
    run.record(StageResult("B", "pass" if b_ok else "fail", {"trades": trades_dev},
                           [] if b_ok else [f"{trades_dev} rebalances < {crit['min_trades']}"],
                           spec.params))
    if not b_ok:
        return _finish(run, "retired")

    # V1 — baseline
    bench = run.dev(panel.benchmark.pct_change()) if panel.benchmark is not None else None
    m1 = metrics.summary(dev_r, bench, crit["rf_annual"], run.dev(base.turnover), trades_dev)
    v1_reasons = _bar_reasons(m1, bar)
    run.record(StageResult("V1", "fail" if v1_reasons else "pass", m1, v1_reasons, spec.params))
    if v1_reasons:
        return _finish(run, "retired")

    # V2 — one pass through the declared grid, pick on a plateau
    grid = validation.grid(spec.param_grid) or [spec.params]
    sweep: dict[str, pd.Series] = {}
    for i, g in enumerate(grid):
        p = {**spec.params, **g}
        r = run.dev(run.backtest(p).returns)
        sweep[validation.params_key(g)] = r
        ledger.append("trial", trial_id=f"{spec.strategy_id}-r{spec.revision}-V2sweep-{i}",
                      strategy_id=spec.strategy_id, family=spec.family, revision=spec.revision,
                      stage="V2sweep", verdict="info", window="development",
                      window_start=windows.dev_start.isoformat(),
                      window_end=windows.dev_end.isoformat(), params=p,
                      metrics=_jsonable({"sharpe": metrics.sharpe(r, crit["rf_annual"])}),
                      reasons=[], data_mode=panel.data_mode, spec_hash=spec.spec_hash)
    score = {k: metrics.calmar(v) for k, v in sweep.items()}      # recovery-factor style pick
    best_key = max(score, key=score.get)
    best = next(g for g in grid if validation.params_key(g) == best_key)
    sharpe_by = {k: metrics.sharpe(v, crit["rf_annual"]) for k, v in sweep.items()}
    stability, cliff = validation.neighbourhood_stability(sharpe_by, best, spec.param_grid)
    chosen = {**spec.params, **best}
    gain = sharpe_by[best_key] - m1["sharpe"]
    if gain < crit["optimization"]["min_improvement"]:
        chosen = dict(spec.params)                       # keep defaults unless clearly better
    run.chosen = chosen
    v2_reasons = []
    if stability < crit["optimization"]["min_neighbourhood_stability"]:
        v2_reasons.append(f"neighbourhood stability {stability:.2f} < "
                          f"{crit['optimization']['min_neighbourhood_stability']}")
    if cliff:
        v2_reasons.append("cliff: a neighbouring parameter loses money")
    run.record(StageResult("V2", "fail" if v2_reasons else "pass",
                           {"sharpe": sharpe_by.get(validation.params_key(
                               {k: chosen[k] for k in spec.param_grid}), m1["sharpe"]),
                            "stability": stability, "grid_size": len(grid)},
                           v2_reasons, chosen))
    if v2_reasons:
        return _finish(run, "retired")

    # V3 — robustness
    stressed = run.dev(run.backtest(chosen, cost_mod.load(run.product).scaled(
        crit["robustness"]["cost_multiplier"])).returns)
    chosen_dev = run.dev(run.backtest(chosen).returns)
    run.dev_returns = chosen_dev
    rb = crit["robustness"]
    m3 = {"sharpe": metrics.sharpe(chosen_dev, crit["rf_annual"]),
          "stressed_sharpe": metrics.sharpe(stressed, crit["rf_annual"]),
          "bootstrap_p05_sharpe": validation.bootstrap_sharpe_quantile(chosen_dev, 0.05),
          "block_consistency": validation.block_consistency(chosen_dev, rb["blocks"])}
    v3_reasons = []
    if m3["stressed_sharpe"] < rb["min_stressed_sharpe"]:
        v3_reasons.append(f"Sharpe at {rb['cost_multiplier']}x costs {m3['stressed_sharpe']:.2f} "
                          f"< {rb['min_stressed_sharpe']}")
    if m3["bootstrap_p05_sharpe"] < rb["min_bootstrap_p05_sharpe"]:
        v3_reasons.append(f"bootstrap 5th-percentile Sharpe {m3['bootstrap_p05_sharpe']:.2f} "
                          f"< {rb['min_bootstrap_p05_sharpe']}")
    if m3["block_consistency"] < rb["min_block_consistency"]:
        v3_reasons.append(f"only {m3['block_consistency']:.0%} of blocks profitable")
    run.record(StageResult("V3", "fail" if v3_reasons else "pass", m3, v3_reasons, chosen))
    if v3_reasons:
        return _finish(run, "retired")

    # V4 — walk-forward (warnings only, as in the desk design)
    wf = validation.walk_forward(sweep) if len(sweep) > 1 else {"oos_sharpe": m3["sharpe"],
                                                                "efficiency": 1.0}
    v4_warn = []
    if wf["efficiency"] < crit["walk_forward"]["warn_below_efficiency"]:
        v4_warn.append(f"walk-forward efficiency {wf['efficiency']:.2f} < "
                       f"{crit['walk_forward']['warn_below_efficiency']}")
    run.record(StageResult("V4", "warn" if v4_warn else "pass",
                           {"oos_sharpe": wf["oos_sharpe"], "efficiency": wf["efficiency"]},
                           v4_warn, chosen))

    # V5 — selection bias over every trial the desk has ever run
    srs = ledger.trial_sharpes()
    n_trials = max(len(srs), 1)
    dsr = metrics.deflated_sharpe(chosen_dev, srs, n_trials)
    pbo = metrics.pbo_cscv(pd.DataFrame(sweep), crit["selection_bias"]["pbo_blocks"]) \
        if len(sweep) > 1 else float("nan")
    sb = crit["selection_bias"]
    m5 = {"deflated_sharpe": dsr, "pbo": pbo, "n_trials": n_trials,
          "sharpe": m3["sharpe"]}
    v5_reasons, v5_warn = [], []
    if dsr < sb["min_deflated_sharpe"]:
        v5_reasons.append(f"deflated Sharpe {dsr:.2f} < {sb['min_deflated_sharpe']} "
                          f"over {n_trials} trials (luck line)")
    elif dsr < sb["warn_deflated_sharpe"]:
        v5_warn.append(f"deflated Sharpe {dsr:.2f} below the confidence line")
    if np.isfinite(pbo) and pbo > sb["max_pbo"]:
        v5_reasons.append(f"PBO {pbo:.2f} > {sb['max_pbo']}")
    if bench is not None and m3["sharpe"] < metrics.sharpe(bench, crit["rf_annual"]):
        v5_warn.append("does not beat buy-and-hold NIFTY 50 on Sharpe")
    run.record(StageResult("V5", "fail" if v5_reasons else ("warn" if v5_warn else "pass"),
                           m5, v5_reasons + v5_warn, chosen))
    if v5_reasons:
        return _finish(run, "retired")

    # V6 — the sealed hold-out, once
    final = run.backtest(chosen)
    hold = validation.window(final.returns, windows.holdout_start, windows.holdout_end)
    hb = validation.window(panel.benchmark.pct_change(), windows.holdout_start,
                           windows.holdout_end) if panel.benchmark is not None else None
    trades_h = int((validation.window(final.turnover, windows.holdout_start,
                                      windows.holdout_end) > 0).sum())
    m6 = metrics.summary(hold, hb, crit["rf_annual"],
                         validation.window(final.turnover, windows.holdout_start,
                                           windows.holdout_end), trades_h)
    v6_reasons = _bar_reasons(m6, bar)
    res6 = StageResult("V6", "fail" if v6_reasons else "pass", m6, v6_reasons, chosen,
                       window="holdout")
    run.record(res6)
    return _finish(run, "retired" if v6_reasons else "validated")


def _bar_reasons(m: dict, bar: dict) -> list[str]:
    out = []
    if m["sharpe"] < bar["min_sharpe"]:
        out.append(f"Sharpe {m['sharpe']:.2f} < {bar['min_sharpe']}")
    if m["max_drawdown"] < -bar["max_drawdown"]:
        out.append(f"max drawdown {m['max_drawdown']:.1%} worse than -{bar['max_drawdown']:.0%}")
    if m.get("annual_turnover", 0) > bar["max_annual_turnover"]:
        out.append(f"turnover {m['annual_turnover']:.1f}x/yr > {bar['max_annual_turnover']}")
    return out


def _finish(run: Run, outcome: str) -> tuple[str, Run]:
    failed = next((r for r in run.results if r.verdict == "fail"), None)
    run.ledger.append("verdict", strategy_id=run.spec.strategy_id, revision=run.spec.revision,
                      family=run.spec.family, outcome=outcome,
                      failed_stage=failed.stage if failed else None,
                      reasons=failed.reasons if failed else [], params=run.chosen or run.spec.params,
                      data_mode=run.panel.data_mode)
    if failed:   # a lesson the proposer reads next cycle
        run.ledger.append("lesson", strategy_id=run.spec.strategy_id, family=run.spec.family,
                          stage=failed.stage, text=f"{run.spec.title}: {'; '.join(failed.reasons)}")
    append_results(run.spec, run.results, outcome)
    return outcome, run
