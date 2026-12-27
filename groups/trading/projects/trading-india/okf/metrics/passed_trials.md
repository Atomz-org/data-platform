---
type: Metric
title: Passed trials
description: ''
okf_x_kind: simple
okf_x_model: fct_backtest_trials
okf_x_time_column: started_at
okf_x_kg_node: metric:passed_trials
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(case when verdict = 'pass' then 1 else 0 end)`
* **Built on:** [fct_backtest_trials](/tables/fct_backtest_trials.md)
* **Dimensions:** `data_mode`, `stage`, `verdict`, `window_name`
* **Derived from it:** [stage_pass_rate](/metrics/stage_pass_rate.md)
