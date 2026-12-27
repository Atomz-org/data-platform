---
type: Concept
title: MutualFundOrder
description: One Coin mutual fund purchase or redemption, with amount, units and NAV.
okf_x_tier: group
okf_x_parent: Order
okf_x_abstract: false
okf_x_identity: order_key
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `account_ref` | string | [foreign_key](/roles/foreign_key.md) |
| `amount` | decimal | [money_amount](/roles/money_amount.md) |
| `fund` | string | [free_text](/roles/free_text.md) |
| `order_id` | string | [natural_key](/roles/natural_key.md) |
| `order_key` | string | [surrogate_key](/roles/surrogate_key.md) |
| `order_timestamp` | timestamp | [event_time](/roles/event_time.md) |
| `status` | string | [status_enum](/roles/status_enum.md) |
| `transaction_type` | string | [status_enum](/roles/status_enum.md) |

# Relations

* [customer_places_order](/relations/customer_places_order.md) — Customer places Order
* [mutual_fund_order_in_broker_account](/relations/mutual_fund_order_in_broker_account.md) — MutualFundOrder is placed in BrokerAccount
* [order_contains_product](/relations/order_contains_product.md) — Order contains Product
* [order_settled_by_payment](/relations/order_settled_by_payment.md) — Order settled by Payment
