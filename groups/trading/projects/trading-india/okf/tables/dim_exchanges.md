---
type: Table
title: dim_exchanges
description: 'marts at grain: undeclared'
okf_x_source_of_truth: true
okf_x_table_confidence: 0.0
okf_x_concept: Exchange
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:dim_exchanges
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `exchange_code` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |

# Concept

Instantiates [Exchange](/concepts/Exchange.md).

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
