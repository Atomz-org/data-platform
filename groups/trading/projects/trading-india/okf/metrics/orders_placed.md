---
type: Metric
title: Orders
description: Orders the holder placed, by order date; group by status or transaction_type.
okf_x_kind: simple
okf_x_model: fct_broker_orders
okf_x_time_column: order_date
okf_x_kg_node: metric:orders_placed
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(order_key)`
* **Built on:** [fct_broker_orders](/tables/fct_broker_orders.md)
* **Dimensions:** `order_type`, `product`, `status`, `transaction_type`
* **Derived from it:** [order_completion_rate](/metrics/order_completion_rate.md)
