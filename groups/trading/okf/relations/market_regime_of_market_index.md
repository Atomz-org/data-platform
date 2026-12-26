---
type: Relation
title: market_regime_of_market_index
description: Regimes are fitted on the benchmark index only.
okf_x_tier: group
okf_x_domain: MarketRegime
okf_x_range: MarketIndex
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is classified by
---

# Reading it

* MarketRegime classifies MarketIndex
* Reverse: MarketIndex is classified by MarketRegime

# Between

* Domain: [MarketRegime](/concepts/MarketRegime.md)
* Range: [MarketIndex](/concepts/MarketIndex.md)
