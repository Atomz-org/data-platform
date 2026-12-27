---
type: Relation
title: strategy_revision_of_strategy
description: A strategy is revised, never repaired; each revision is judged on its
  own.
okf_x_tier: group
okf_x_domain: StrategyRevision
okf_x_range: Strategy
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: has revision
---

# Reading it

* StrategyRevision is a revision of Strategy
* Reverse: Strategy has revision StrategyRevision

# Between

* Domain: [StrategyRevision](/concepts/StrategyRevision.md)
* Range: [Strategy](/concepts/Strategy.md)
