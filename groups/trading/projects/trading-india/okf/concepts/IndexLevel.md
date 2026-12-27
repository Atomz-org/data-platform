---
type: Concept
title: IndexLevel
description: One index's level for one session.
okf_x_defined_in: group
okf_x_parent: Event
okf_x_identity: index_bar_id
okf_x_kg_node: concept:IndexLevel
okf_x_group_concept: ../../../../okf/concepts/IndexLevel.md
---

Declared by this family: [IndexLevel](../../../../okf/concepts/IndexLevel.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [fct_index_daily](/tables/fct_index_daily.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `close` | decimal | unit_price |
| `index_bar_id` | string | natural_key |
| `index_code` | string | foreign_key |
| `trade_date` | date | event_time |

# Relations

* IndexLevel levels MarketIndex — Every index level belongs to exactly one index.
* IndexLevel is printed in TradingSession — A session exists because the benchmark printed a level that day.
* MarketState is computed from IndexLevel — One state per benchmark level, from data up to that session's close.

# Raw tables that instantiate it

* `market_data.index_bars`

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
