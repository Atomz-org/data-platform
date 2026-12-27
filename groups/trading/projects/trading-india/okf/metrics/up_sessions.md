---
type: Metric
title: Up sessions
description: ''
okf_x_kind: simple
okf_x_model: fct_daily_bars
okf_x_time_column: trade_date
okf_x_kg_node: metric:up_sessions
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(case when ret_1d > 0 then 1 else 0 end)`
* **Built on:** [fct_daily_bars](/tables/fct_daily_bars.md)
* **Dimensions:** `data_mode`
* **Derived from it:** [up_session_ratio](/metrics/up_session_ratio.md)
