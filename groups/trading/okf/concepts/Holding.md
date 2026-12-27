---
type: Concept
title: Holding
description: One demat (or mutual fund) holding of one instrument on one snapshot
  date, with cost, value and unrealised P&L.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: holding_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `account_ref` | string | [foreign_key](/roles/foreign_key.md) |
| `average_price` | decimal | [unit_price](/roles/unit_price.md) |
| `holding_id` | string | [natural_key](/roles/natural_key.md) |
| `last_price` | decimal | [unit_price](/roles/unit_price.md) |
| `market_value` | decimal | [money_amount](/roles/money_amount.md) |
| `quantity` | integer | [quantity](/roles/quantity.md) |
| `snapshot_date` | date | [event_time](/roles/event_time.md) |
| `tradingsymbol` | string | [foreign_key](/roles/foreign_key.md) |
| `unrealised_pnl` | decimal | [money_amount](/roles/money_amount.md) |

# Relations

* [holding_in_broker_account](/relations/holding_in_broker_account.md) — Holding is held in BrokerAccount
* [holding_of_instrument](/relations/holding_of_instrument.md) — Holding is a holding of Instrument
* [holding_on_exchange](/relations/holding_on_exchange.md) — Holding is quoted on Exchange
