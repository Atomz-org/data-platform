---
type: Table
title: fct_account_funds_daily
description: Funds per account segment per snapshot.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: GttTrigger
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_account_funds_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `account_ref` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_broker_accounts](/tables/dim_broker_accounts.md) | 1.00 |
| `available_cash` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |
| `funds_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `net` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |
| `segment` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `snapshot_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |

# Concept

Instantiates [GttTrigger](/concepts/GttTrigger.md).

# Metrics

* [account_net_funds](/metrics/account_net_funds.md)
* [available_cash](/metrics/available_cash.md)

# Lineage

* **Upstream:** `stg_kite__margins`
* **Read by:** `report_metrics_account_net_funds` (trading-science-desk), `report_metrics_available_cash` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
