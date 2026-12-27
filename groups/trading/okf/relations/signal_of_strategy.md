---
type: Relation
title: signal_of_strategy
description: Only validated strategies emit signals.
okf_x_tier: group
okf_x_domain: Signal
okf_x_range: Strategy
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: emits
---

# Reading it

* Signal is emitted by Strategy
* Reverse: Strategy emits Signal

# Between

* Domain: [Signal](/concepts/Signal.md)
* Range: [Strategy](/concepts/Strategy.md)
