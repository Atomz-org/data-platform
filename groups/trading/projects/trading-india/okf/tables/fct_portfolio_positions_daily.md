---
type: Table
title: fct_portfolio_positions_daily
description: Open positions (net view) per snapshot.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: GttTrigger
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_portfolio_positions_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `account_ref` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_broker_accounts](/tables/dim_broker_accounts.md) | 1.00 |
| `in_research_universe` | BOOLEAN | flag | A true/false state of the row. Passes through staging; never aggregated. | 1.00 |
| `pnl` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |
| `position_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `quantity` | BIGINT | quantity | Countable measure. | 1.00 |
| `snapshot_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |

# Concept

Instantiates [GttTrigger](/concepts/GttTrigger.md).

# Metrics

* [open_positions](/metrics/open_positions.md)
* [positions_pnl](/metrics/positions_pnl.md)

# Lineage

* **Upstream:** [dim_instruments](/tables/dim_instruments.md), `stg_kite__positions`
* **Read by:** `report_metrics_open_positions` (trading-science-desk), `report_metrics_positions_pnl` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
