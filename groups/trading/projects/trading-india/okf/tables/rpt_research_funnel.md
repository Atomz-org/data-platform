---
type: Table
title: rpt_research_funnel
description: Revisions reaching, passing and failing each validation stage.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: ValidationStage
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:rpt_research_funnel
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `failed` | BIGINT | quantity | Countable measure. | 1.00 |
| `passed` | BIGINT | quantity | Countable measure. | 1.00 |
| `revisions` | BIGINT | quantity | Countable measure. | 1.00 |
| `stage` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `warned` | BIGINT | quantity | Countable measure. | 1.00 |

# Concept

Instantiates [ValidationStage](/concepts/ValidationStage.md).

# Lineage

* **Upstream:** [fct_backtest_trials](/tables/fct_backtest_trials.md)
* **Read by:** `strategy_leaderboard` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
* **Decision** ADR-0013 — a concept on every node, from dlt extraction to the answers (accepted · 2026-12)
