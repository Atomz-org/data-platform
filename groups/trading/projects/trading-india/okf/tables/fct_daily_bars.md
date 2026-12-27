---
type: Table
title: fct_daily_bars
description: Adjusted prices and returns per instrument per session.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: PriceBar
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_daily_bars
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `adj_close_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `bar_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `close_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `instrument_id` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_instruments](/tables/dim_instruments.md) | 1.00 |
| `log_ret_1d` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `ret_1d` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `trade_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |
| `volume` | BIGINT | quantity | Countable measure. | 1.00 |

# Concept

Instantiates [PriceBar](/concepts/PriceBar.md).

# Metrics

* [avg_daily_log_return](/metrics/avg_daily_log_return.md)
* [log_return_sq_sum](/metrics/log_return_sq_sum.md)
* [log_return_sum](/metrics/log_return_sum.md)
* [mean_squared_log_return](/metrics/mean_squared_log_return.md)
* [realized_volatility_annualized](/metrics/realized_volatility_annualized.md)
* [sessions](/metrics/sessions.md)
* [traded_volume](/metrics/traded_volume.md)
* [up_session_ratio](/metrics/up_session_ratio.md)
* [up_sessions](/metrics/up_sessions.md)

# Lineage

* **Upstream:** `int_bars__adjusted_returns`
* **Downstream:** [fct_feature_store_daily](/tables/fct_feature_store_daily.md), [fct_model_forecasts_daily](/tables/fct_model_forecasts_daily.md)
* **Read by:** `report_metrics_avg_daily_log_return` (trading-science-desk), `report_metrics_log_return_sq_sum` (trading-science-desk), `report_metrics_log_return_sum` (trading-science-desk), `report_metrics_mean_squared_log_return` (trading-science-desk), `report_metrics_sessions` (trading-science-desk), `report_metrics_traded_volume` (trading-science-desk), and 2 more

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
