---
type: Table
title: fct_market_state_daily
description: Rule-based benchmark state (trailing volatility percentile, 200-session
  trend); the baseline for learned regimes.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: MarketState
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_market_state_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `close_level` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `index_code` | VARCHAR | foreign_key | Reference to another concept instance. | 1.00 |
| `market_state_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `trade_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |
| `trend_state` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `vol_21_annualized` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `vol_percentile_1y` | DECIMAL | rate_fraction | A proportion stored as a fraction — 0.15 means 15%. Drawdowns are negative fractions. | 1.00 |
| `volatility_state` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |

# Concept

Instantiates [MarketState](/concepts/MarketState.md).

# Lineage

* **Upstream:** [fct_index_daily](/tables/fct_index_daily.md)
* **Downstream:** [fct_market_regimes_daily](/tables/fct_market_regimes_daily.md)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
* **Decision** ADR-0013 — a concept on every node, from dlt extraction to the answers (accepted · 2026-12)
