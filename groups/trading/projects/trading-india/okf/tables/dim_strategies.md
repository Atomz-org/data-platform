---
type: Table
title: dim_strategies
description: Implemented strategies and their latest research status.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: Strategy
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:dim_strategies
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `research_status` | VARCHAR |  | — | 0.00 |
| `strategy_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |

# Concept

Instantiates [Strategy](/concepts/Strategy.md).

# Lineage

* **Upstream:** `stg_research_ledger__backtest_trials`, `stg_strategy_library__strategy_cards`, `stg_strategy_library__strategy_registry`

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
