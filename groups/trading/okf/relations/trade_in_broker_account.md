---
type: Relation
title: trade_in_broker_account
description: Every fill belongs to one account.
okf_x_tier: group
okf_x_domain: Trade
okf_x_range: BrokerAccount
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: has fill
---

# Reading it

* Trade is filled in BrokerAccount
* Reverse: BrokerAccount has fill Trade

# Between

* Domain: [Trade](/concepts/Trade.md)
* Range: [BrokerAccount](/concepts/BrokerAccount.md)
