---
type: Metric
title: Benchmark sessions
description: ''
okf_x_kind: simple
okf_x_model: fct_index_daily
okf_x_time_column: index_trade_date
okf_x_kg_node: metric:index_sessions
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(index_bar_id)`
* **Built on:** [fct_index_daily](/tables/fct_index_daily.md)
* **Dimensions:** `index_code`
* **Derived from it:** [benchmark_avg_daily_log_return](/metrics/benchmark_avg_daily_log_return.md)
