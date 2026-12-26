---
type: Concept
title: Position
description: One open position (net view) of one instrument on one snapshot date.
  The day and net views are never summed.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: position_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `account_ref` | string | [foreign_key](/roles/foreign_key.md) |
| `pnl` | decimal | [money_amount](/roles/money_amount.md) |
| `position_id` | string | [natural_key](/roles/natural_key.md) |
| `product` | string | [status_enum](/roles/status_enum.md) |
| `quantity` | integer | [quantity](/roles/quantity.md) |
| `snapshot_date` | date | [event_time](/roles/event_time.md) |
| `tradingsymbol` | string | [foreign_key](/roles/foreign_key.md) |

# Relations

* [position_in_broker_account](/relations/position_in_broker_account.md) — Position is open in BrokerAccount
* [position_of_instrument](/relations/position_of_instrument.md) — Position is a position in Instrument
* [position_on_exchange](/relations/position_on_exchange.md) — Position is open on Exchange
