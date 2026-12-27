---
type: Relation
title: mutual_fund_order_in_broker_account
description: Every fund order belongs to one account.
okf_x_tier: group
okf_x_domain: MutualFundOrder
okf_x_range: BrokerAccount
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: has fund order
---

# Reading it

* MutualFundOrder is placed in BrokerAccount
* Reverse: BrokerAccount has fund order MutualFundOrder

# Between

* Domain: [MutualFundOrder](/concepts/MutualFundOrder.md)
* Range: [BrokerAccount](/concepts/BrokerAccount.md)
