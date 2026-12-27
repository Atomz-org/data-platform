---
type: Concept
title: Strategy
description: 'An implemented, versioned trading rule: a hypothesis, its parameters
  and grid, the features it reads and whether it needs F&O. A new idea is a new revision.'
okf_x_defined_in: group
okf_x_parent: Product
okf_x_identity: strategy_id
okf_x_kg_node: concept:Strategy
okf_x_group_concept: ../../../../okf/concepts/Strategy.md
---

Declared by this family: [Strategy](../../../../okf/concepts/Strategy.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [dim_strategies](/tables/dim_strategies.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `card_id` | string | foreign_key |
| `family` | string | status_enum |
| `requires_fno` | boolean | flag |
| `revision` | integer | quantity |
| `strategy_id` | string | natural_key |

# Relations

* BacktestTrial tests Strategy — Every trial is one stage of one strategy revision.
* Order contains Product — Needs a line-item bridge in any physical model.
* Signal is emitted by Strategy — Only validated strategies emit signals.
* Strategy implements StrategyCard — Optional — a strategy names the published card whose idea it tests. Strategies without a card cite a paper.
* StrategyRevision is a revision of Strategy — A strategy is revised, never repaired; each revision is judged on its own.
* Subscription for product Product — 

# Raw tables that instantiate it

* `strategy_library.strategy_registry`

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
