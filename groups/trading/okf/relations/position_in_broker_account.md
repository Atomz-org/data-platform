---
type: Relation
title: position_in_broker_account
description: Every position snapshot belongs to one account.
okf_x_tier: group
okf_x_domain: Position
okf_x_range: BrokerAccount
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: has open
---

# Reading it

* Position is open in BrokerAccount
* Reverse: BrokerAccount has open Position

# Between

* Domain: [Position](/concepts/Position.md)
* Range: [BrokerAccount](/concepts/BrokerAccount.md)
