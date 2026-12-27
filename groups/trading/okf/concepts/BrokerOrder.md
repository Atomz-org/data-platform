---
type: Concept
title: BrokerOrder
description: One equity or F&O order in the account, as last seen after the close
  (status, type, product, quantities, prices). Placed by the account holder in Kite,
  never by the desk.
okf_x_tier: group
okf_x_parent: Order
okf_x_abstract: false
okf_x_identity: order_key
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `account_ref` | string | [foreign_key](/roles/foreign_key.md) |
| `average_price` | decimal | [unit_price](/roles/unit_price.md) |
| `filled_quantity` | integer | [quantity](/roles/quantity.md) |
| `order_id` | string | [natural_key](/roles/natural_key.md) |
| `order_key` | string | [surrogate_key](/roles/surrogate_key.md) |
| `order_timestamp` | timestamp | [event_time](/roles/event_time.md) |
| `price` | decimal | [unit_price](/roles/unit_price.md) |
| `quantity` | integer | [quantity](/roles/quantity.md) |
| `status` | string | [status_enum](/roles/status_enum.md) |
| `tradingsymbol` | string | [foreign_key](/roles/foreign_key.md) |
| `transaction_type` | string | [status_enum](/roles/status_enum.md) |

# Relations

* [broker_order_in_broker_account](/relations/broker_order_in_broker_account.md) — BrokerOrder is placed in BrokerAccount
* [broker_order_of_instrument](/relations/broker_order_of_instrument.md) — BrokerOrder is an order for Instrument
* [broker_order_on_exchange](/relations/broker_order_on_exchange.md) — BrokerOrder is sent to Exchange
* [customer_places_order](/relations/customer_places_order.md) — Customer places Order
* [order_contains_product](/relations/order_contains_product.md) — Order contains Product
* [order_settled_by_payment](/relations/order_settled_by_payment.md) — Order settled by Payment
* [trade_fills_broker_order](/relations/trade_fills_broker_order.md) — Trade fills BrokerOrder
