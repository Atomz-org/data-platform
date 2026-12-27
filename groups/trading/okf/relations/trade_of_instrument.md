---
type: Relation
title: trade_of_instrument
description: Optional, as for Holding.
okf_x_tier: group
okf_x_domain: Trade
okf_x_range: Instrument
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is traded as
---

# Reading it

* Trade is a fill of Instrument
* Reverse: Instrument is traded as Trade

# Between

* Domain: [Trade](/concepts/Trade.md)
* Range: [Instrument](/concepts/Instrument.md)
