---
type: Table
title: fct_strategy_leaderboard
description: One row per strategy revision with development, deflated and hold-out
  results.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: BacktestTrial
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_strategy_leaderboard
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `deflated_sharpe` | DECIMAL | probability | A probability in [0, 1] (classifier output, deflated Sharpe, PBO). Tested with `between 0 and 1`. | 1.00 |
| `dev_sharpe` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `holdout_cagr` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `holdout_max_drawdown` | DECIMAL | rate_fraction | A proportion stored as a fraction — 0.15 means 15%. Drawdowns are negative fractions. | 1.00 |
| `holdout_sharpe` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `outcome` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `pbo` | DECIMAL | probability | A probability in [0, 1] (classifier output, deflated Sharpe, PBO). Tested with `between 0 and 1`. | 1.00 |
| `revision` | BIGINT | ordinal | A position in an ordered list (a rank on a market list, a value's place in a payload). Ordered and compared, never summed or averaged; a part of the row's key, never the key itself. | 1.00 |
| `strategy_id` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_strategies](/tables/dim_strategies.md) | 1.00 |
| `strategy_revision_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |

# Concept

Instantiates [BacktestTrial](/concepts/BacktestTrial.md).

# Lineage

* **Upstream:** [fct_backtest_trials](/tables/fct_backtest_trials.md)
* **Read by:** `strategy_leaderboard` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
* **Decision** ADR-0013 — a concept on every node, from dlt extraction to the answers (accepted · 2026-12)
