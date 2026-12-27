---
type: Relation
title: position_of_instrument
description: Optional, as for Holding — only positions inside the desk's universe
  resolve to an Instrument.
okf_x_tier: group
okf_x_domain: Position
okf_x_range: Instrument
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is held as a position
---

# Reading it

* Position is a position in Instrument
* Reverse: Instrument is held as a position Position

# Between

* Domain: [Position](/concepts/Position.md)
* Range: [Instrument](/concepts/Instrument.md)
