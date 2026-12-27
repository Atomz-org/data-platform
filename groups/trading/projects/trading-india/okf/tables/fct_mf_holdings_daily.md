---
type: Table
title: fct_mf_holdings_daily
description: Mutual fund holdings per snapshot, valued at the last NAV.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: GttTrigger
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_mf_holdings_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `account_ref` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_broker_accounts](/tables/dim_broker_accounts.md) | 1.00 |
| `average_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `cost_value` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |
| `fund` | VARCHAR | free_text | Unstructured text. Never a dimension. | 1.00 |
| `holding_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `isin` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `last_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `market_value` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |
| `reported_pnl` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |
| `return_on_cost` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `snapshot_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |
| `units` | BIGINT | quantity | Countable measure. | 1.00 |
| `unrealised_pnl` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |

# Concept

Instantiates [GttTrigger](/concepts/GttTrigger.md).

# Metrics

* [mf_cost_value](/metrics/mf_cost_value.md)
* [mf_holdings_count](/metrics/mf_holdings_count.md)
* [mf_market_value](/metrics/mf_market_value.md)

# Lineage

* **Upstream:** `stg_kite__mf_holdings`
* **Read by:** `report_metrics_mf_cost_value` (trading-science-desk), `report_metrics_mf_holdings_count` (trading-science-desk), `report_metrics_mf_market_value` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
