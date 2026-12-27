---
type: Relation
title: broker_order_in_broker_account
description: Every order belongs to one account.
okf_x_tier: group
okf_x_domain: BrokerOrder
okf_x_range: BrokerAccount
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: has order
---

# Reading it

* BrokerOrder is placed in BrokerAccount
* Reverse: BrokerAccount has order BrokerOrder

# Between

* Domain: [BrokerOrder](/concepts/BrokerOrder.md)
* Range: [BrokerAccount](/concepts/BrokerAccount.md)
