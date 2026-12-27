---
type: Metric
title: Mutual fund orders completed (INR)
description: Completed orders' amounts; group by transaction_type for purchases and
  redemptions.
okf_x_kind: simple
okf_x_model: fct_mf_orders
okf_x_time_column: order_date
okf_x_kg_node: metric:mf_invested_amount
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(case when is_complete then amount else 0 end)`
* **Built on:** [fct_mf_orders](/tables/fct_mf_orders.md)
* **Dimensions:** `fund`, `status`, `transaction_type`
