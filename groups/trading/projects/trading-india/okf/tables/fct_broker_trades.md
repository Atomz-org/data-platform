---
type: Table
title: fct_broker_trades
description: Fills of the holder's orders, with their value.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: PriceBar
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_broker_trades
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `account_ref` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_broker_accounts](/tables/dim_broker_accounts.md) | 1.00 |
| `average_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `fill_timestamp` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |
| `in_research_universe` | BOOLEAN | flag | A true/false state of the row. Passes through staging; never aggregated. | 1.00 |
| `order_key` | VARCHAR | foreign_key | Reference to another concept instance. FK to [fct_broker_orders](/tables/fct_broker_orders.md) | 1.00 |
| `quantity` | BIGINT | quantity | Countable measure. | 1.00 |
| `trade_date` | DATE | reference_date | A date the row refers to that is not its own event time (a window boundary). No freshness monitor. | 1.00 |
| `trade_id` | VARCHAR | natural_key | Business key from the source system. | 1.00 |
| `trade_key` | VARCHAR | surrogate_key | Generated key (primary key) | 1.00 |
| `trade_value` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |
| `tradingsymbol` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_instruments](/tables/dim_instruments.md) | 1.00 |
| `transaction_type` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |

# Concept

Instantiates [PriceBar](/concepts/PriceBar.md).

# Metrics

* [fills](/metrics/fills.md)
* [traded_value](/metrics/traded_value.md)

# Lineage

* **Upstream:** [dim_instruments](/tables/dim_instruments.md), `stg_kite__trades`
* **Read by:** `report_metrics_fills` (trading-science-desk), `report_metrics_traded_value` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
