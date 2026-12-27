---
type: Relation
title: strategy_implements_card
description: Optional — a strategy names the published card whose idea it tests. Strategies
  without a card cite a paper.
okf_x_tier: group
okf_x_domain: Strategy
okf_x_range: StrategyCard
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is implemented by
---

# Reading it

* Strategy implements StrategyCard
* Reverse: StrategyCard is implemented by Strategy

# Between

* Domain: [Strategy](/concepts/Strategy.md)
* Range: [StrategyCard](/concepts/StrategyCard.md)
