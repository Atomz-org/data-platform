---
type: Table
title: dim_broker_accounts
description: Each Kite account's latest entitlements.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: BrokerAccount
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:dim_broker_accounts
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `account_ref` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `as_of_date` | DATE | reference_date | A date the row refers to that is not its own event time (a window boundary). No freshness monitor. | 1.00 |
| `broker` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `has_fno_product` | BOOLEAN | flag | A true/false state of the row. Passes through staging; never aggregated. | 1.00 |

# Concept

Instantiates [BrokerAccount](/concepts/BrokerAccount.md).

# Metrics

* [broker_accounts](/metrics/broker_accounts.md)

# Lineage

* **Upstream:** `stg_kite__profile`
* **Read by:** `report_metrics_broker_accounts` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
