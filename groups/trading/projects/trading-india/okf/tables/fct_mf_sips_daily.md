---
type: Table
title: fct_mf_sips_daily
description: The SIP book per snapshot date.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: GttTrigger
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_mf_sips_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `account_ref` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_broker_accounts](/tables/dim_broker_accounts.md) | 1.00 |
| `completed_instalments` | BIGINT | quantity | Countable measure. | 1.00 |
| `frequency` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `fund` | VARCHAR | free_text | Unstructured text. Never a dimension. | 1.00 |
| `instalment_amount` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |
| `is_active` | BOOLEAN | flag | A true/false state of the row. Passes through staging; never aggregated. | 1.00 |
| `next_instalment` | DATE | reference_date | A date the row refers to that is not its own event time (a window boundary). No freshness monitor. | 1.00 |
| `sip_id` | VARCHAR | natural_key | Business key from the source system. | 1.00 |
| `sip_key` | VARCHAR | surrogate_key | Generated key (primary key) | 1.00 |
| `snapshot_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |
| `status` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |

# Concept

Instantiates [GttTrigger](/concepts/GttTrigger.md).

# Metrics

* [active_sips](/metrics/active_sips.md)
* [sip_instalment_amount](/metrics/sip_instalment_amount.md)

# Lineage

* **Upstream:** `stg_kite__mf_sips`
* **Read by:** `report_metrics_active_sips` (trading-science-desk), `report_metrics_sip_instalment_amount` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
