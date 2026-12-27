---
type: Metric
title: Sessions
description: ''
okf_x_kind: simple
okf_x_model: fct_daily_bars
okf_x_time_column: trade_date
okf_x_kg_node: metric:sessions
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(bar_id)`
* **Built on:** [fct_daily_bars](/tables/fct_daily_bars.md)
* **Dimensions:** `data_mode`
* **Derived from it:** [avg_daily_log_return](/metrics/avg_daily_log_return.md), [mean_squared_log_return](/metrics/mean_squared_log_return.md), [up_session_ratio](/metrics/up_session_ratio.md)
