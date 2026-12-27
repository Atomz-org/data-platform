---
type: Metric
title: Share of orders completed
description: ''
okf_x_kind: ratio
okf_x_model: fct_broker_orders
okf_x_time_column: order_date
okf_x_kg_node: metric:order_completion_rate
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `complete_orders` / `orders_placed` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_broker_orders](/tables/fct_broker_orders.md)
* **Dimensions:** `order_type`, `product`, `status`, `transaction_type`
* **Built from:** [complete_orders](/metrics/complete_orders.md), [orders_placed](/metrics/orders_placed.md)
