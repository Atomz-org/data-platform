---
type: Metric
title: Benchmark mean daily log return
description: ''
okf_x_kind: ratio
okf_x_model: fct_index_daily
okf_x_time_column: index_trade_date
okf_x_kg_node: metric:benchmark_avg_daily_log_return
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `index_log_return_sum` / `index_sessions` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_index_daily](/tables/fct_index_daily.md)
* **Dimensions:** `index_code`
* **Built from:** [index_log_return_sum](/metrics/index_log_return_sum.md), [index_sessions](/metrics/index_sessions.md)
