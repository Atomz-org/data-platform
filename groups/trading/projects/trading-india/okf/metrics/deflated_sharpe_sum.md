---
type: Metric
title: Deflated Sharpe sum
description: ''
okf_x_kind: simple
okf_x_model: fct_backtest_trials
okf_x_time_column: started_at
okf_x_kg_node: metric:deflated_sharpe_sum
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(deflated_sharpe)`
* **Built on:** [fct_backtest_trials](/tables/fct_backtest_trials.md)
* **Dimensions:** `data_mode`, `stage`, `verdict`, `window_name`
* **Derived from it:** [avg_deflated_sharpe](/metrics/avg_deflated_sharpe.md)
