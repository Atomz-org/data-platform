---
type: Metric
title: Kite sessions with a return
description: ''
okf_x_kind: simple
okf_x_model: fct_broker_prices_daily
okf_x_time_column: trade_date
okf_x_kg_node: metric:broker_return_sessions
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(case when log_ret_1d is not null then 1 else 0 end)`
* **Built on:** [fct_broker_prices_daily](/tables/fct_broker_prices_daily.md)
* **Dimensions:** `tradingsymbol`
* **Derived from it:** [broker_avg_daily_log_return](/metrics/broker_avg_daily_log_return.md)
