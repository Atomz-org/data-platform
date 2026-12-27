---
type: Relation
title: market_feature_of_instrument
description: A feature row is one instrument's state after one session close.
okf_x_tier: group
okf_x_domain: MarketFeature
okf_x_range: Instrument
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is described by
---

# Reading it

* MarketFeature describes Instrument
* Reverse: Instrument is described by MarketFeature

# Between

* Domain: [MarketFeature](/concepts/MarketFeature.md)
* Range: [Instrument](/concepts/Instrument.md)
