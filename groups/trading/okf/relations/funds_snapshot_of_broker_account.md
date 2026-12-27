---
type: Relation
title: funds_snapshot_of_broker_account
description: One row per account segment per snapshot date.
okf_x_tier: group
okf_x_domain: FundsSnapshot
okf_x_range: BrokerAccount
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is funded by
---

# Reading it

* FundsSnapshot funds BrokerAccount
* Reverse: BrokerAccount is funded by FundsSnapshot

# Between

* Domain: [FundsSnapshot](/concepts/FundsSnapshot.md)
* Range: [BrokerAccount](/concepts/BrokerAccount.md)
