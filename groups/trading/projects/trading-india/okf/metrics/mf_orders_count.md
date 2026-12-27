---
type: Metric
title: Mutual fund orders
description: ''
okf_x_kind: simple
okf_x_model: fct_mf_orders
okf_x_time_column: order_date
okf_x_kg_node: metric:mf_orders_count
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(order_key)`
* **Built on:** [fct_mf_orders](/tables/fct_mf_orders.md)
* **Dimensions:** `fund`, `status`, `transaction_type`
