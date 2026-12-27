---
type: Table
title: fct_strategy_signals_daily
description: Target weights of validated strategies (decided at the close, executed
  next open).
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: Signal
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_strategy_signals_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `signal_id` | VARCHAR |  | (primary key) | 0.00 |
| `target_weight` | DECIMAL | weight | A portfolio weight as a fraction of capital. Sums to gross exposure within one strategy and session only. | 1.00 |

# Concept

Instantiates [Signal](/concepts/Signal.md).

# Metrics

* [avg_gross_exposure](/metrics/avg_gross_exposure.md)
* [gross_weight_sum](/metrics/gross_weight_sum.md)
* [signal_sessions](/metrics/signal_sessions.md)

# Lineage

* **Upstream:** `stg_research_ledger__signals`
* **Read by:** `report_metrics_avg_gross_exposure` (trading-science-desk), `report_metrics_gross_weight_sum` (trading-science-desk), `report_metrics_signal_sessions` (trading-science-desk), `strategy_leaderboard` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
* **Decision** ADR-0006 — Long-only cash equity, next-open execution, F&O as research only (accepted · 2026-12)
