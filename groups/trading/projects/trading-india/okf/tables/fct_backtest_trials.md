---
type: Table
title: fct_backtest_trials
description: Every validation trial in the ledger.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: BacktestTrial
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_backtest_trials
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `deflated_sharpe` | VARCHAR |  | — | 0.00 |
| `pbo` | VARCHAR |  | — | 0.00 |
| `strategy_id` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_strategies](/tables/dim_strategies.md) | 1.00 |
| `trial_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |

# Concept

Instantiates [BacktestTrial](/concepts/BacktestTrial.md).

# Metrics

* [avg_deflated_sharpe](/metrics/avg_deflated_sharpe.md)
* [avg_trial_sharpe](/metrics/avg_trial_sharpe.md)
* [deflated_sharpe_count](/metrics/deflated_sharpe_count.md)
* [deflated_sharpe_sum](/metrics/deflated_sharpe_sum.md)
* [passed_trials](/metrics/passed_trials.md)
* [sharpe_count](/metrics/sharpe_count.md)
* [sharpe_sum](/metrics/sharpe_sum.md)
* [stage_pass_rate](/metrics/stage_pass_rate.md)
* [strategies_tried](/metrics/strategies_tried.md)
* [trial_count](/metrics/trial_count.md)
* [trials](/metrics/trials.md)

# Lineage

* **Upstream:** `stg_research_ledger__backtest_trials`, `stg_strategy_library__strategy_registry`
* **Downstream:** [fct_strategy_leaderboard](/tables/fct_strategy_leaderboard.md), [rpt_research_funnel](/tables/rpt_research_funnel.md)
* **Read by:** `report_metrics_avg_deflated_sharpe` (trading-science-desk), `report_metrics_avg_trial_sharpe` (trading-science-desk), `report_metrics_deflated_sharpe_count` (trading-science-desk), `report_metrics_deflated_sharpe_sum` (trading-science-desk), `report_metrics_passed_trials` (trading-science-desk), `report_metrics_sharpe_count` (trading-science-desk), and 5 more

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
