---
type: Relation
title: gtt_trigger_in_broker_account
description: Every GTT belongs to one account.
okf_x_tier: group
okf_x_domain: GttTrigger
okf_x_range: BrokerAccount
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: has GTT
---

# Reading it

* GttTrigger stands in BrokerAccount
* Reverse: BrokerAccount has GTT GttTrigger

# Between

* Domain: [GttTrigger](/concepts/GttTrigger.md)
* Range: [BrokerAccount](/concepts/BrokerAccount.md)
