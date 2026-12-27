---
type: Metric
title: Filled order value (INR)
description: ''
okf_x_kind: simple
okf_x_model: fct_broker_orders
okf_x_time_column: order_date
okf_x_kg_node: metric:filled_order_value
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(filled_value)`
* **Built on:** [fct_broker_orders](/tables/fct_broker_orders.md)
* **Dimensions:** `order_type`, `product`, `status`, `transaction_type`
