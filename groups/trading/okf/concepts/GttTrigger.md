---
type: Concept
title: GttTrigger
description: One good-till-triggered order standing in the account on one snapshot
  date - type, status, trigger prices and its first leg. Created by the account holder
  in Kite, never by the desk.
okf_x_tier: group
okf_x_parent: Order
okf_x_abstract: false
okf_x_identity: gtt_key
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `account_ref` | string | [foreign_key](/roles/foreign_key.md) |
| `gtt_id` | string | [natural_key](/roles/natural_key.md) |
| `gtt_key` | string | [surrogate_key](/roles/surrogate_key.md) |
| `last_price` | decimal | [unit_price](/roles/unit_price.md) |
| `snapshot_date` | date | [event_time](/roles/event_time.md) |
| `status` | string | [status_enum](/roles/status_enum.md) |
| `tradingsymbol` | string | [foreign_key](/roles/foreign_key.md) |
| `trigger_type` | string | [status_enum](/roles/status_enum.md) |

# Relations

* [customer_places_order](/relations/customer_places_order.md) — Customer places Order
* [gtt_trigger_in_broker_account](/relations/gtt_trigger_in_broker_account.md) — GttTrigger stands in BrokerAccount
* [gtt_trigger_of_instrument](/relations/gtt_trigger_of_instrument.md) — GttTrigger is a GTT for Instrument
* [gtt_trigger_on_exchange](/relations/gtt_trigger_on_exchange.md) — GttTrigger is set on Exchange
* [order_contains_product](/relations/order_contains_product.md) — Order contains Product
* [order_settled_by_payment](/relations/order_settled_by_payment.md) — Order settled by Payment
