---
type: Metric
title: Mean daily log return (Kite)
description: Group by tradingsymbol. Unadjusted closes, so a split day is in it.
okf_x_kind: ratio
okf_x_model: fct_broker_prices_daily
okf_x_time_column: trade_date
okf_x_kg_node: metric:broker_avg_daily_log_return
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `broker_log_return_sum` / `broker_return_sessions` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_broker_prices_daily](/tables/fct_broker_prices_daily.md)
* **Dimensions:** `tradingsymbol`
* **Built from:** [broker_log_return_sum](/metrics/broker_log_return_sum.md), [broker_return_sessions](/metrics/broker_return_sessions.md)
