---
type: Relation
title: price_bar_of_instrument
description: Every session bar belongs to exactly one instrument.
okf_x_tier: group
okf_x_domain: PriceBar
okf_x_range: Instrument
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is priced by
---

# Reading it

* PriceBar prices Instrument
* Reverse: Instrument is priced by PriceBar

# Between

* Domain: [PriceBar](/concepts/PriceBar.md)
* Range: [Instrument](/concepts/Instrument.md)
