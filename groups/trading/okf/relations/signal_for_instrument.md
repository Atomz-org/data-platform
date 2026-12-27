---
type: Relation
title: signal_for_instrument
description: A signal is one instrument's target weight.
okf_x_tier: group
okf_x_domain: Signal
okf_x_range: Instrument
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is targeted by
---

# Reading it

* Signal targets Instrument
* Reverse: Instrument is targeted by Signal

# Between

* Domain: [Signal](/concepts/Signal.md)
* Range: [Instrument](/concepts/Instrument.md)
