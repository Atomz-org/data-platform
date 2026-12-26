---
type: Relation
title: market_feature_from_price_bar
description: One feature row per daily bar, from bars up to that session's close.
okf_x_tier: group
okf_x_domain: MarketFeature
okf_x_range: PriceBar
okf_x_cardinality: ONE_TO_ONE
okf_x_inverse: computes
---

# Reading it

* MarketFeature is computed from PriceBar
* Reverse: PriceBar computes MarketFeature

# Between

* Domain: [MarketFeature](/concepts/MarketFeature.md)
* Range: [PriceBar](/concepts/PriceBar.md)
