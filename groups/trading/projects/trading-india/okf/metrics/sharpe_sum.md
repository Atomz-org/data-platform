---
type: Metric
title: Sum of trial Sharpe ratios
description: ''
okf_x_kind: simple
okf_x_model: fct_backtest_trials
okf_x_time_column: started_at
okf_x_kg_node: metric:sharpe_sum
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(sharpe)`
* **Built on:** [fct_backtest_trials](/tables/fct_backtest_trials.md)
* **Dimensions:** `data_mode`, `stage`, `verdict`, `window_name`
* **Derived from it:** [avg_trial_sharpe](/metrics/avg_trial_sharpe.md)
