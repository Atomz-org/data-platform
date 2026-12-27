---
type: Table
title: fct_mf_orders
description: Coin mutual fund orders, as last seen.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: GttTrigger
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_mf_orders
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `account_ref` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_broker_accounts](/tables/dim_broker_accounts.md) | 1.00 |
| `amount` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |
| `average_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `fund` | VARCHAR | free_text | Unstructured text. Never a dimension. | 1.00 |
| `is_complete` | BOOLEAN | flag | A true/false state of the row. Passes through staging; never aggregated. | 1.00 |
| `order_date` | DATE | reference_date | A date the row refers to that is not its own event time (a window boundary). No freshness monitor. | 1.00 |
| `order_id` | VARCHAR | natural_key | Business key from the source system. | 1.00 |
| `order_key` | VARCHAR | surrogate_key | Generated key (primary key) | 1.00 |
| `status` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `transaction_type` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `units` | BIGINT | quantity | Countable measure. | 1.00 |

# Concept

Instantiates [GttTrigger](/concepts/GttTrigger.md).

# Metrics

* [mf_invested_amount](/metrics/mf_invested_amount.md)
* [mf_orders_count](/metrics/mf_orders_count.md)

# Lineage

* **Upstream:** `stg_kite__mf_orders`
* **Read by:** `report_metrics_mf_invested_amount` (trading-science-desk), `report_metrics_mf_orders_count` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
