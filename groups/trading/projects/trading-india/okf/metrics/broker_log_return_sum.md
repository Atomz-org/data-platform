---
type: Metric
title: Kite log return sum
description: ''
okf_x_kind: simple
okf_x_model: fct_broker_prices_daily
okf_x_time_column: trade_date
okf_x_kg_node: metric:broker_log_return_sum
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(log_ret_1d)`
* **Built on:** [fct_broker_prices_daily](/tables/fct_broker_prices_daily.md)
* **Dimensions:** `tradingsymbol`
* **Derived from it:** [broker_avg_daily_log_return](/metrics/broker_avg_daily_log_return.md)
