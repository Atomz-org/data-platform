"""One research cycle: propose, validate, allocate, remember.

    uv run tst loop run strategy-research            # one cycle, 3 candidates
    uv run tst loop run strategy-research --budget 10

What a cycle writes, and where it goes:

| output | path | committed |
|---|---|---|
| every trial, verdict, lesson | `research/ledger.jsonl` | yes (append-only) |
| pre-registered card + results | `research/cards/<id>/rev-<n>.md` | yes |
| sealed hold-out boundary | `research/holdout.yaml` | yes (written once) |
| HRP allocation over validated strategies | `research/portfolio.json` | yes |
| desk state for the next session | `STATE.md` (repo root) | yes |
| signals, forecasts, regimes | `data/research/*.parquet` | no — landed by dlt |
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime

import pandas as pd

from trading_india import catalog
from trading_india.backtest import costs as cost_mod
from trading_india.backtest import engine, validation
from trading_india.loop import proposer
from trading_india.loop.ledger import Ledger
from trading_india.loop.stages import run_stages, sealed_holdout
from trading_india.science import panel as panel_mod
from trading_india.science.panel import MarketPanel
from trading_india.science.regime import causal_regimes
from trading_india.science.volatility import causal_garch_forecast
from trading_india.sources.research_ledger import outputs_dir
from trading_india.strategies import library

STATE = catalog.REPO_ROOT / "STATE.md"


@dataclass
class CycleReport:
    proposed: list[str]
    outcomes: dict[str, str]
    proposal_source: str
    notes: str
    validated: list[str]


def leaderboard(ledger: Ledger) -> list[dict]:
    """Latest verdict per strategy revision, with its development and hold-out numbers."""
    rows: dict[tuple[str, int], dict] = {}
    for r in ledger.records():
        key = (r.get("strategy_id"), r.get("revision"))
        if r.get("kind") == "trial" and r.get("stage") in ("V3", "V5", "V6"):
            row = rows.setdefault(key, {"strategy_id": key[0], "revision": key[1]})
            m = r.get("metrics", {})
            if r["stage"] == "V3":
                row["dev_sharpe"] = m.get("sharpe")
            elif r["stage"] == "V5":
                row["deflated_sharpe"] = m.get("deflated_sharpe")
                row["pbo"] = m.get("pbo")
            else:
                row["holdout_sharpe"] = m.get("sharpe")
                row["holdout_max_drawdown"] = m.get("max_drawdown")
        if r.get("kind") == "verdict":
            row = rows.setdefault(key, {"strategy_id": key[0], "revision": key[1]})
            row.update(outcome=r["outcome"], failed_stage=r.get("failed_stage"),
                       family=r.get("family"), params=r.get("params"))
    return sorted(rows.values(), key=lambda x: (x.get("outcome") != "validated",
                                                -(x.get("holdout_sharpe") or -9)))


def validated(ledger: Ledger) -> list[dict]:
    return [r for r in leaderboard(ledger) if r.get("outcome") == "validated"]


def science_outputs(panel: MarketPanel, with_ml: bool = True) -> dict[str, int]:
    """Regimes, GARCH and (optionally) model forecasts as parquet for dlt to land."""
    out = outputs_dir()
    written = {}
    if panel.benchmark is not None:
        reg = causal_regimes(panel.benchmark)
        garch = causal_garch_forecast(panel.benchmark.pct_change())
        df = reg.join(garch, how="left").reset_index(names="regime_date")
        df["index_code"] = catalog.BENCHMARK_INDEX
        df["regime_id"] = df["index_code"] + "|" + df["regime_date"].dt.date.astype(str)
        df.to_parquet(out / "market_regimes.parquet", index=False)
        written["market_regimes"] = len(df)
    if with_ml:
        fc = library.ml_forecast(panel)
        if not fc.proba.empty:
            long = fc.proba.stack().rename("prob_up").reset_index()
            long.columns = ["forecast_date", "instrument_id", "model_id", "prob_up"]
            long["forecast_id"] = (long["model_id"] + "|" + long["instrument_id"] + "|"
                                   + long["forecast_date"].dt.date.astype(str))
            long["label"] = "triple_barrier_10d_win"
            long.to_parquet(out / "model_forecasts.parquet", index=False)
            written["model_forecasts"] = len(long)
            catalog.research_dir().mkdir(parents=True, exist_ok=True)
            (catalog.research_dir() / "model_scores.json").write_text(
                json.dumps({"scores": fc.scores, "permutation_importance": fc.importance},
                           indent=2, sort_keys=True), encoding="utf-8")
    return written


def signals_and_portfolio(panel: MarketPanel, ledger: Ledger) -> dict:
    """Signals for validated strategies, and an HRP split across them (development returns)."""
    from trading_india.science.portfolio import hrp

    windows = sealed_holdout(panel)
    rows, dev_streams = [], {}
    for v in validated(ledger):
        spec = library.REGISTRY.get(v["strategy_id"])
        if spec is None or spec.requires_fno:
            continue
        params = v.get("params") or spec.params
        w = spec.target_weights(panel, params)
        res = engine.run(w, panel.open, panel.close, cost_mod.load())
        dev_streams[spec.strategy_id] = validation.window(res.returns, windows.dev_start,
                                                          windows.dev_end)
        long = w.stack().rename("target_weight").reset_index()
        long.columns = ["signal_date", "instrument_id", "target_weight"]
        long = long[long["target_weight"].abs() > 1e-9]
        long["strategy_id"] = spec.strategy_id
        rows.append(long)
    if rows:
        sig = pd.concat(rows, ignore_index=True)
        sig["signal_id"] = (sig["strategy_id"] + "|" + sig["instrument_id"] + "|"
                            + sig["signal_date"].dt.date.astype(str))
        sig.to_parquet(outputs_dir() / "signals.parquet", index=False)
    alloc = hrp(pd.DataFrame(dev_streams)) if dev_streams else pd.Series(dtype=float)
    payload = {"method": "hierarchical_risk_parity", "fitted_on": "development window",
               "holdout_start": windows.holdout_start.isoformat(),
               "weights": {k: round(float(v), 4) for k, v in alloc.items()},
               "data_mode": panel.data_mode}
    (catalog.research_dir() / "portfolio.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def write_state(ledger: Ledger, report: CycleReport, portfolio: dict, panel: MarketPanel) -> None:
    board = leaderboard(ledger)
    fam = ledger.family_record()
    lines = [
        "# STATE.md — research desk state", "",
        "Regenerated by every research cycle (`tst loop run strategy-research`). Read it at the "
        "start of a session; never hand-edit it.", "",
        f"- **Last cycle:** {datetime.now(UTC).isoformat(timespec='seconds')} · data mode "
        f"`{panel.data_mode}` · proposer `{report.proposal_source}`",
        f"- **Ledger:** {len(ledger.records())} records, "
        f"{'chain intact' if not ledger.verify() else 'CHAIN BROKEN'} · head `{ledger.head()[:12]}`",
        f"- **Trials counted for DSR:** {len(ledger.trial_sharpes())}",
        f"- **Hold-out sealed from:** {sealed_holdout(panel).holdout_start.isoformat()}",
        "- **Autonomy:** L1 (report only; results land through reviewed PRs)", "",
        "## Leaderboard", "",
        "| strategy | rev | outcome | failed at | dev Sharpe | DSR | PBO | hold-out Sharpe |",
        "|---|---:|---|---|---:|---:|---:|---:|",
    ]

    def f(x, pct=False):
        return "—" if x is None else (f"{x:.1%}" if pct else f"{x:.2f}")
    for r in board:
        lines.append(f"| `{r['strategy_id']}` | {r['revision']} | {r.get('outcome', 'running')} | "
                     f"{r.get('failed_stage') or '—'} | {f(r.get('dev_sharpe'))} | "
                     f"{f(r.get('deflated_sharpe'))} | {f(r.get('pbo'))} | "
                     f"{f(r.get('holdout_sharpe'))} |")
    lines += ["", "## Family record (validated / retired)", ""]
    lines += [f"- `{k}`: {w} / {lo}" for k, (w, lo) in sorted(fam.items())] or ["- none yet"]
    lines += ["", "## Portfolio (HRP over validated, long-only strategies)", ""]
    lines += [f"- `{k}`: {v:.1%}" for k, v in portfolio.get("weights", {}).items()] or ["- empty"]
    lines += ["", "## Lessons (latest first)", ""]
    lines += [f"- {x['text']}" for x in reversed(ledger.lessons()[-10:])] or ["- none yet"]
    lines += ["", "## This cycle", "",
              f"- proposed: {', '.join(f'`{s}`' for s in report.proposed) or 'nothing'}",
              f"- outcomes: {', '.join(f'`{k}` {v}' for k, v in report.outcomes.items()) or '—'}",
              f"- notes: {report.notes or '—'}", ""]
    if panel.data_mode == "synthetic":
        lines += ["> Synthetic data: these numbers test the machinery, not the market. "
                  "Re-run with `TST_DATA_MODE=yahoo` for real NSE history.", ""]
    STATE.write_text("\n".join(lines), encoding="utf-8")


def run_cycle(budget: int = 3, panel: MarketPanel | None = None,
              ledger: Ledger | None = None, with_ml: bool = True) -> CycleReport:
    panel = panel or panel_mod.load()
    ledger = ledger or Ledger()
    problems = ledger.verify()
    if problems:
        raise RuntimeError("research ledger chain is broken; refusing to append:\n  "
                           + "\n  ".join(problems))
    sealed_holdout(panel)
    prop = proposer.propose(library.REGISTRY, ledger, budget, leaderboard(ledger))
    proposer.write_leads(prop)
    outcomes = {}
    for sid in prop.strategies:
        spec = library.get(sid)
        if spec.family == "machine_learning" and not with_ml:
            continue
        outcomes[sid], _ = run_stages(spec, panel, ledger)
    report = CycleReport(prop.strategies, outcomes, prop.source, prop.notes,
                         [v["strategy_id"] for v in validated(ledger)])
    portfolio = signals_and_portfolio(panel, ledger)
    write_state(ledger, report, portfolio, panel)
    return report
