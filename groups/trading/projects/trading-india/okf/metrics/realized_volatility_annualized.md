---
type: Metric
title: Realised volatility (annualised)
description: sqrt(252 x (E[r^2] - E[r]^2)) over the queried sessions, per instrument.
okf_x_kind: derived
okf_x_model: fct_daily_bars
okf_x_time_column: trade_date
okf_x_kg_node: metric:realized_volatility_annualized
---

# Definition

* **Kind:** `derived`
* **Expression:** derived
* **Built on:** [fct_daily_bars](/tables/fct_daily_bars.md)
* **Dimensions:** `data_mode`
* **Built from:** [avg_daily_log_return](/metrics/avg_daily_log_return.md), [mean_squared_log_return](/metrics/mean_squared_log_return.md)
