---
type: Metric
title: Mean deflated Sharpe
description: ''
okf_x_kind: ratio
okf_x_model: fct_backtest_trials
okf_x_time_column: started_at
okf_x_kg_node: metric:avg_deflated_sharpe
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `deflated_sharpe_sum` / `deflated_sharpe_count` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_backtest_trials](/tables/fct_backtest_trials.md)
* **Dimensions:** `data_mode`, `stage`, `verdict`, `window_name`
* **Built from:** [deflated_sharpe_count](/metrics/deflated_sharpe_count.md), [deflated_sharpe_sum](/metrics/deflated_sharpe_sum.md)
