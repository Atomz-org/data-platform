---
type: Table
title: fct_broker_prices_daily
description: Kite daily closes and log returns.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: PriceBar
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_broker_prices_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `candle_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `close_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `log_ret_1d` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `trade_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |
| `tradingsymbol` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_instruments](/tables/dim_instruments.md) | 1.00 |

# Concept

Instantiates [PriceBar](/concepts/PriceBar.md).

# Metrics

* [broker_avg_daily_log_return](/metrics/broker_avg_daily_log_return.md)
* [broker_log_return_sum](/metrics/broker_log_return_sum.md)
* [broker_return_sessions](/metrics/broker_return_sessions.md)

# Lineage

* **Upstream:** `stg_kite__candles`
* **Read by:** `report_metrics_broker_avg_daily_log_return` (trading-science-desk), `report_metrics_broker_log_return_sum` (trading-science-desk), `report_metrics_broker_return_sessions` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
