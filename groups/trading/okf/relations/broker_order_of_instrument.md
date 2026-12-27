---
type: Relation
title: broker_order_of_instrument
description: Optional, as for Holding - only orders inside the desk's universe resolve
  to an Instrument.
okf_x_tier: group
okf_x_domain: BrokerOrder
okf_x_range: Instrument
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is ordered as
---

# Reading it

* BrokerOrder is an order for Instrument
* Reverse: Instrument is ordered as BrokerOrder

# Between

* Domain: [BrokerOrder](/concepts/BrokerOrder.md)
* Range: [Instrument](/concepts/Instrument.md)
