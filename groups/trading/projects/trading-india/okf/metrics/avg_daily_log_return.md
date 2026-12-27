---
type: Metric
title: Mean daily log return
description: Group by instrument; a mean across instruments of different volatility
  is not a return anyone earned.
okf_x_kind: ratio
okf_x_model: fct_daily_bars
okf_x_time_column: trade_date
okf_x_kg_node: metric:avg_daily_log_return
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `log_return_sum` / `sessions` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_daily_bars](/tables/fct_daily_bars.md)
* **Dimensions:** `data_mode`
* **Built from:** [log_return_sum](/metrics/log_return_sum.md), [sessions](/metrics/sessions.md)
* **Derived from it:** [realized_volatility_annualized](/metrics/realized_volatility_annualized.md)
