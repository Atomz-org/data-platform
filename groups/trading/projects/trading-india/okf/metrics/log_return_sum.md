---
type: Metric
title: Log return sum
description: ''
okf_x_kind: simple
okf_x_model: fct_daily_bars
okf_x_time_column: trade_date
okf_x_kg_node: metric:log_return_sum
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(log_ret_1d)`
* **Built on:** [fct_daily_bars](/tables/fct_daily_bars.md)
* **Dimensions:** `data_mode`
* **Derived from it:** [avg_daily_log_return](/metrics/avg_daily_log_return.md)
