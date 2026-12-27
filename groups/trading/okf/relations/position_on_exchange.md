---
type: Relation
title: position_on_exchange
description: The exchange (or segment, such as NFO) the position is open on.
okf_x_tier: group
okf_x_domain: Position
okf_x_range: Exchange
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: has open
---

# Reading it

* Position is open on Exchange
* Reverse: Exchange has open Position

# Between

* Domain: [Position](/concepts/Position.md)
* Range: [Exchange](/concepts/Exchange.md)
