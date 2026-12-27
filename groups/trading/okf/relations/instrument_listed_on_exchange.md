---
type: Relation
title: instrument_listed_on_exchange
description: Every instrument has one primary listing.
okf_x_tier: group
okf_x_domain: Instrument
okf_x_range: Exchange
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: lists
---

# Reading it

* Instrument is listed on Exchange
* Reverse: Exchange lists Instrument

# Between

* Domain: [Instrument](/concepts/Instrument.md)
* Range: [Exchange](/concepts/Exchange.md)
