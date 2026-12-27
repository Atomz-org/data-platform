"""What the research loop produced, landed raw like any other source.

The loop never writes to the warehouse directly. It appends to
`research/ledger.jsonl` (committed, hash-chained, append-only) and writes its
large outputs — daily signals, model forecasts, regime probabilities — as
parquet under `data/research/` (not committed). This source lands all of them,
so research results get staging models, tests, lineage, semantic metrics and
knowledge-graph nodes exactly like market data does (ADR-0002: everything
enters through dlt).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import dlt

from trading_india import catalog
from trading_india._compat import annotate

OUTPUTS = catalog.DATA_DIR / "research"


def _parquet_rows(name: str) -> Iterator[dict[str, Any]]:
    path = OUTPUTS / f"{name}.parquet"
    if not path.exists():
        return
    import pandas as pd

    for row in pd.read_parquet(path).to_dict("records"):
        yield {k: (v.date() if hasattr(v, "date") and k.endswith("_date") else v)
               for k, v in row.items()}


@dlt.resource(name="backtest_trials", write_disposition="merge", primary_key="trial_id")
@annotate(
    source="research_ledger",
    concept="BacktestTrial",
    grain="one validation-stage run of one strategy revision",
    description="Every trial the research loop ran, from the append-only ledger: stage, "
                "window, parameters, statistics and the gate's verdict. Nothing is deleted.",
    roles={
        "trial_id": "natural_key",
        "strategy_id": "foreign_key",
        "revision": "quantity",
        "stage": "status_enum",
        "verdict": "status_enum",
        "window_name": "status_enum",
        "params_json": "free_text",
        "started_at": "event_time",
        "window_start": "reference_date",
        "window_end": "reference_date",
        "sharpe": "ratio_statistic",
        "sortino": "ratio_statistic",
        "calmar": "ratio_statistic",
        "cagr": "return_fraction",
        "max_drawdown": "rate_fraction",
        "annual_turnover": "ratio_statistic",
        "deflated_sharpe": "probability",
        "pbo": "probability",
        "trades": "quantity",
        "n_trials": "quantity",
        "reasons": "free_text",
        "record_hash": "free_text",
        "data_mode": "status_enum",
    },
    links={"strategy_id": "Strategy"},
)
def backtest_trials() -> Iterator[dict[str, Any]]:
    ledger = catalog.research_dir() / "ledger.jsonl"
    if not ledger.exists():
        return
    for line in ledger.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("kind") != "trial":
            continue
        m = rec.get("metrics", {})
        yield {
            "trial_id": rec["trial_id"], "strategy_id": rec["strategy_id"],
            "revision": rec.get("revision", 1), "stage": rec["stage"],
            "verdict": rec["verdict"], "window_name": rec.get("window", "development"),
            "params_json": json.dumps(rec.get("params", {}), sort_keys=True),
            "started_at": rec["at"], "window_start": rec.get("window_start"),
            "window_end": rec.get("window_end"),
            "sharpe": m.get("sharpe"), "sortino": m.get("sortino"), "calmar": m.get("calmar"),
            "cagr": m.get("cagr"), "max_drawdown": m.get("max_drawdown"),
            "annual_turnover": m.get("annual_turnover"),
            "deflated_sharpe": m.get("deflated_sharpe"), "pbo": m.get("pbo"),
            "trades": m.get("trades"), "n_trials": m.get("n_trials"),
            "reasons": "; ".join(rec.get("reasons", [])),
            "record_hash": rec["hash"], "data_mode": rec.get("data_mode", "synthetic"),
        }


@dlt.resource(name="signals", write_disposition="replace", primary_key="signal_id")
@annotate(
    source="research_ledger",
    concept="Signal",
    grain="one strategy's target weight for one instrument on one session",
    description="Target portfolio weights decided at the close, executed at the next open. "
                "Only strategies that passed the hold-out produce signals.",
    roles={
        "signal_id": "natural_key",
        "strategy_id": "foreign_key",
        "instrument_id": "foreign_key",
        "signal_date": "event_time",
        "target_weight": "weight",
    },
    links={"strategy_id": "Strategy", "instrument_id": "Instrument"},
)
def signals() -> Iterator[dict[str, Any]]:
    yield from _parquet_rows("signals")


@dlt.resource(name="model_forecasts", write_disposition="replace", primary_key="forecast_id")
@annotate(
    source="research_ledger",
    concept="ModelForecast",
    grain="one model's out-of-sample forecast for one instrument on one session",
    description="Walk-forward, purged out-of-sample probabilities that the triple-barrier "
                "label is a profit-take, per model in the zoo and their soft-vote ensemble.",
    roles={
        "forecast_id": "natural_key",
        "model_id": "status_enum",
        "instrument_id": "foreign_key",
        "forecast_date": "event_time",
        "prob_up": "probability",
        "label": "status_enum",
    },
    links={"instrument_id": "Instrument"},
)
def model_forecasts() -> Iterator[dict[str, Any]]:
    yield from _parquet_rows("model_forecasts")


@dlt.resource(name="market_regimes", write_disposition="replace", primary_key="regime_id")
@annotate(
    source="research_ledger",
    concept="MarketRegime",
    grain="one benchmark index per session",
    description="Causal market regimes: a Gaussian mixture refit on an expanding window, "
                "plus a GARCH(1,1) one-day volatility forecast for the benchmark.",
    roles={
        "regime_id": "natural_key",
        "index_code": "foreign_key",
        "regime_date": "event_time",
        "regime_label": "status_enum",
        "stress_probability": "probability",
        "garch_vol_forecast": "ratio_statistic",
    },
    links={"index_code": "MarketIndex"},
)
def market_regimes() -> Iterator[dict[str, Any]]:
    yield from _parquet_rows("market_regimes")


@dlt.source(name="research_ledger")
def research_ledger_source():
    return backtest_trials, signals, model_forecasts, market_regimes


def outputs_dir() -> Path:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    return OUTPUTS
