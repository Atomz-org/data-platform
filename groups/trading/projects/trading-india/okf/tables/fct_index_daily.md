---
type: Table
title: fct_index_daily
description: 'marts at grain: undeclared'
okf_x_source_of_truth: true
okf_x_table_confidence: 0.0
okf_x_concept: IndexLevel
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_index_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `close_level` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `index_bar_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |

# Concept

Instantiates [IndexLevel](/concepts/IndexLevel.md).

# Metrics

* [benchmark_avg_daily_log_return](/metrics/benchmark_avg_daily_log_return.md)
* [index_log_return_sum](/metrics/index_log_return_sum.md)
* [index_sessions](/metrics/index_sessions.md)

# Lineage

* **Upstream:** `int_index__daily`
* **Downstream:** [fct_market_state_daily](/tables/fct_market_state_daily.md)
* **Read by:** `report_metrics_benchmark_avg_daily_log_return` (trading-science-desk), `report_metrics_index_log_return_sum` (trading-science-desk), `report_metrics_index_sessions` (trading-science-desk), `research_loop` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
