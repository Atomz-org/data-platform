---
type: Relation
title: market_state_from_index_level
description: One state per benchmark level, from data up to that session's close.
okf_x_tier: group
okf_x_domain: MarketState
okf_x_range: IndexLevel
okf_x_cardinality: ONE_TO_ONE
okf_x_inverse: computes
---

# Reading it

* MarketState is computed from IndexLevel
* Reverse: IndexLevel computes MarketState

# Between

* Domain: [MarketState](/concepts/MarketState.md)
* Range: [IndexLevel](/concepts/IndexLevel.md)
