---
type: Metric
title: Trials with a deflated Sharpe
description: ''
okf_x_kind: simple
okf_x_model: fct_backtest_trials
okf_x_time_column: started_at
okf_x_kg_node: metric:deflated_sharpe_count
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(case when deflated_sharpe is not null then 1 else 0 end)`
* **Built on:** [fct_backtest_trials](/tables/fct_backtest_trials.md)
* **Dimensions:** `data_mode`, `stage`, `verdict`, `window_name`
* **Derived from it:** [avg_deflated_sharpe](/metrics/avg_deflated_sharpe.md)
