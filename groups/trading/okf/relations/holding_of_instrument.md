---
type: Relation
title: holding_of_instrument
description: Optional — only holdings inside the desk's universe resolve to an Instrument;
  the rest keep their trading symbol.
okf_x_tier: group
okf_x_domain: Holding
okf_x_range: Instrument
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is held as
---

# Reading it

* Holding is a holding of Instrument
* Reverse: Instrument is held as Holding

# Between

* Domain: [Holding](/concepts/Holding.md)
* Range: [Instrument](/concepts/Instrument.md)
