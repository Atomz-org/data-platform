---
type: Metric
title: Completed orders
description: ''
okf_x_kind: simple
okf_x_model: fct_broker_orders
okf_x_time_column: order_date
okf_x_kg_node: metric:complete_orders
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(case when is_complete then 1 else 0 end)`
* **Built on:** [fct_broker_orders](/tables/fct_broker_orders.md)
* **Dimensions:** `order_type`, `product`, `status`, `transaction_type`
* **Derived from it:** [order_completion_rate](/metrics/order_completion_rate.md)
