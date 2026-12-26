---
type: Relation
title: holding_in_broker_account
description: Every holding snapshot belongs to one account.
okf_x_tier: group
okf_x_domain: Holding
okf_x_range: BrokerAccount
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: holds
---

# Reading it

* Holding is held in BrokerAccount
* Reverse: BrokerAccount holds Holding

# Between

* Domain: [Holding](/concepts/Holding.md)
* Range: [BrokerAccount](/concepts/BrokerAccount.md)
