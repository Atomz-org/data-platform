---
type: Relation
title: holding_on_exchange
description: The exchange Kite values the holding on (NSE or BSE).
okf_x_tier: group
okf_x_domain: Holding
okf_x_range: Exchange
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: quotes
---

# Reading it

* Holding is quoted on Exchange
* Reverse: Exchange quotes Holding

# Between

* Domain: [Holding](/concepts/Holding.md)
* Range: [Exchange](/concepts/Exchange.md)
