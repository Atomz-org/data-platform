---
type: Relation
title: price_bar_on_exchange
description: The venue whose official close the bar carries.
okf_x_tier: group
okf_x_domain: PriceBar
okf_x_range: Exchange
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: quotes
---

# Reading it

* PriceBar is quoted on Exchange
* Reverse: Exchange quotes PriceBar

# Between

* Domain: [PriceBar](/concepts/PriceBar.md)
* Range: [Exchange](/concepts/Exchange.md)
