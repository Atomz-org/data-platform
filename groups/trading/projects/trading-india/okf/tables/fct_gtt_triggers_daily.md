---
type: Table
title: fct_gtt_triggers_daily
description: GTTs standing in the account per snapshot date.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: PriceBar
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_gtt_triggers_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `account_ref` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_broker_accounts](/tables/dim_broker_accounts.md) | 1.00 |
| `exchange_code` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_exchanges](/tables/dim_exchanges.md) | 1.00 |
| `gtt_id` | VARCHAR | natural_key | Business key from the source system. | 1.00 |
| `gtt_key` | VARCHAR | surrogate_key | Generated key (primary key) | 1.00 |
| `in_research_universe` | BOOLEAN | flag | A true/false state of the row. Passes through staging; never aggregated. | 1.00 |
| `last_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `leg_quantity` | BIGINT | quantity | Countable measure. | 1.00 |
| `snapshot_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |
| `status` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `tradingsymbol` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_instruments](/tables/dim_instruments.md) | 1.00 |

# Concept

Instantiates [PriceBar](/concepts/PriceBar.md).

# Metrics

* [gtt_count](/metrics/gtt_count.md)

# Lineage

* **Upstream:** [dim_instruments](/tables/dim_instruments.md), `stg_kite__gtt_triggers`
* **Read by:** `report_metrics_gtt_count` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
