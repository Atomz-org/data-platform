---
type: Concept
title: BrokerAccount
description: One brokerage account's entitlements (exchanges, products, order types).
  Identified by a one-way reference, never by the client ID, name or email.
okf_x_tier: group
okf_x_parent: Agreement
okf_x_abstract: false
okf_x_identity: account_ref
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `account_ref` | string | [natural_key](/roles/natural_key.md) |
| `broker` | string | [status_enum](/roles/status_enum.md) |
| `exchanges` | string | [free_text](/roles/free_text.md) |
| `products` | string | [free_text](/roles/free_text.md) |
| `user_type` | string | [status_enum](/roles/status_enum.md) |

# Relations

* [broker_order_in_broker_account](/relations/broker_order_in_broker_account.md) — BrokerOrder is placed in BrokerAccount
* [funds_snapshot_of_broker_account](/relations/funds_snapshot_of_broker_account.md) — FundsSnapshot funds BrokerAccount
* [gtt_trigger_in_broker_account](/relations/gtt_trigger_in_broker_account.md) — GttTrigger stands in BrokerAccount
* [holding_in_broker_account](/relations/holding_in_broker_account.md) — Holding is held in BrokerAccount
* [mutual_fund_order_in_broker_account](/relations/mutual_fund_order_in_broker_account.md) — MutualFundOrder is placed in BrokerAccount
* [mutual_fund_sip_in_broker_account](/relations/mutual_fund_sip_in_broker_account.md) — MutualFundSip runs in BrokerAccount
* [position_in_broker_account](/relations/position_in_broker_account.md) — Position is open in BrokerAccount
* [trade_in_broker_account](/relations/trade_in_broker_account.md) — Trade is filled in BrokerAccount
