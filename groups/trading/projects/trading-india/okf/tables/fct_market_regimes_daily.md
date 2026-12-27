---
type: Table
title: fct_market_regimes_daily
description: Learned (GMM) regimes and GARCH volatility beside the rule-based state.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: MarketRegime
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_market_regimes_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `regime_id` | VARCHAR |  | (primary key) | 0.00 |

# Concept

Instantiates [MarketRegime](/concepts/MarketRegime.md).

# Metrics

* [regime_sessions](/metrics/regime_sessions.md)

# Lineage

* **Upstream:** [fct_market_state_daily](/tables/fct_market_state_daily.md), `stg_research_ledger__market_regimes`
* **Read by:** `report_metrics_regime_sessions` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
