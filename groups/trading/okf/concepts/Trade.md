---
type: Concept
title: Trade
description: One fill of one order, with its quantity and price. A fill's value adds
  across fills; its price never does.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: trade_key
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `account_ref` | string | [foreign_key](/roles/foreign_key.md) |
| `average_price` | decimal | [unit_price](/roles/unit_price.md) |
| `fill_timestamp` | timestamp | [event_time](/roles/event_time.md) |
| `order_id` | string | [foreign_key](/roles/foreign_key.md) |
| `quantity` | integer | [quantity](/roles/quantity.md) |
| `trade_id` | string | [natural_key](/roles/natural_key.md) |
| `trade_key` | string | [surrogate_key](/roles/surrogate_key.md) |
| `tradingsymbol` | string | [foreign_key](/roles/foreign_key.md) |
| `transaction_type` | string | [status_enum](/roles/status_enum.md) |

# Relations

* [trade_fills_broker_order](/relations/trade_fills_broker_order.md) — Trade fills BrokerOrder
* [trade_in_broker_account](/relations/trade_in_broker_account.md) — Trade is filled in BrokerAccount
* [trade_of_instrument](/relations/trade_of_instrument.md) — Trade is a fill of Instrument
* [trade_on_exchange](/relations/trade_on_exchange.md) — Trade is filled on Exchange
