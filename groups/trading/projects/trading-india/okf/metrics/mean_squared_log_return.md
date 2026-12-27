---
type: Metric
title: Mean squared daily log return
description: ''
okf_x_kind: ratio
okf_x_model: fct_daily_bars
okf_x_time_column: trade_date
okf_x_kg_node: metric:mean_squared_log_return
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `log_return_sq_sum` / `sessions` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_daily_bars](/tables/fct_daily_bars.md)
* **Dimensions:** `data_mode`
* **Built from:** [log_return_sq_sum](/metrics/log_return_sq_sum.md), [sessions](/metrics/sessions.md)
* **Derived from it:** [realized_volatility_annualized](/metrics/realized_volatility_annualized.md)
