---
type: Relation
title: trade_fills_broker_order
description: A fill belongs to one order; an order can have several fills.
okf_x_tier: group
okf_x_domain: Trade
okf_x_range: BrokerOrder
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is filled by
---

# Reading it

* Trade fills BrokerOrder
* Reverse: BrokerOrder is filled by Trade

# Between

* Domain: [Trade](/concepts/Trade.md)
* Range: [BrokerOrder](/concepts/BrokerOrder.md)
