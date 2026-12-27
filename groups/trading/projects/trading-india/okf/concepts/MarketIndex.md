---
type: Concept
title: MarketIndex
description: A published index level series (NIFTY 50, NIFTY BANK, India VIX) used
  as benchmark or market state.
okf_x_defined_in: group
okf_x_parent: Product
okf_x_identity: index_code
okf_x_kg_node: concept:MarketIndex
okf_x_group_concept: ../../../../okf/concepts/MarketIndex.md
---

Declared by this family: [MarketIndex](../../../../okf/concepts/MarketIndex.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [dim_market_indices](/tables/dim_market_indices.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `index_code` | string | natural_key |
| `is_volatility_index` | boolean | flag |

# Relations

* IndexLevel levels MarketIndex — Every index level belongs to exactly one index.
* MarketRegime classifies MarketIndex — Regimes are fitted on the benchmark index only.
* MarketState reads MarketIndex — The state is read from the benchmark index only.
* Order contains Product — Needs a line-item bridge in any physical model.
* Subscription for product Product — 

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
