---
type: Relation
title: mutual_fund_sip_in_broker_account
description: Every SIP belongs to one account.
okf_x_tier: group
okf_x_domain: MutualFundSip
okf_x_range: BrokerAccount
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: has SIP
---

# Reading it

* MutualFundSip runs in BrokerAccount
* Reverse: BrokerAccount has SIP MutualFundSip

# Between

* Domain: [MutualFundSip](/concepts/MutualFundSip.md)
* Range: [BrokerAccount](/concepts/BrokerAccount.md)
