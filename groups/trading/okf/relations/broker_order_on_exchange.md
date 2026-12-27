---
type: Relation
title: broker_order_on_exchange
description: The exchange (or segment, such as NFO) the order goes to.
okf_x_tier: group
okf_x_domain: BrokerOrder
okf_x_range: Exchange
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: receives
---

# Reading it

* BrokerOrder is sent to Exchange
* Reverse: Exchange receives BrokerOrder

# Between

* Domain: [BrokerOrder](/concepts/BrokerOrder.md)
* Range: [Exchange](/concepts/Exchange.md)
