---
type: Relation
title: trade_on_exchange
description: The exchange the fill happened on.
okf_x_tier: group
okf_x_domain: Trade
okf_x_range: Exchange
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: fills
---

# Reading it

* Trade is filled on Exchange
* Reverse: Exchange fills Trade

# Between

* Domain: [Trade](/concepts/Trade.md)
* Range: [Exchange](/concepts/Exchange.md)
