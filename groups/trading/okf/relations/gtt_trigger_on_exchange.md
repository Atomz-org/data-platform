---
type: Relation
title: gtt_trigger_on_exchange
description: The exchange the GTT's order would go to.
okf_x_tier: group
okf_x_domain: GttTrigger
okf_x_range: Exchange
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: holds GTT
---

# Reading it

* GttTrigger is set on Exchange
* Reverse: Exchange holds GTT GttTrigger

# Between

* Domain: [GttTrigger](/concepts/GttTrigger.md)
* Range: [Exchange](/concepts/Exchange.md)
