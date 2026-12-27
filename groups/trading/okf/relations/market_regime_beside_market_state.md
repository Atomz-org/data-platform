---
type: Relation
title: market_regime_beside_market_state
description: The learned regime and the rule-based state of the same session, side
  by side.
okf_x_tier: group
okf_x_domain: MarketRegime
okf_x_range: MarketState
okf_x_cardinality: ONE_TO_ONE
okf_x_inverse: is the baseline for
---

# Reading it

* MarketRegime is compared with MarketState
* Reverse: MarketState is the baseline for MarketRegime

# Between

* Domain: [MarketRegime](/concepts/MarketRegime.md)
* Range: [MarketState](/concepts/MarketState.md)
