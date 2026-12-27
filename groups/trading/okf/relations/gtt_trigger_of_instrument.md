---
type: Relation
title: gtt_trigger_of_instrument
description: Optional, as for Holding.
okf_x_tier: group
okf_x_domain: GttTrigger
okf_x_range: Instrument
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: has GTT
---

# Reading it

* GttTrigger is a GTT for Instrument
* Reverse: Instrument has GTT GttTrigger

# Between

* Domain: [GttTrigger](/concepts/GttTrigger.md)
* Range: [Instrument](/concepts/Instrument.md)
