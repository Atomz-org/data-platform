---
type: Metric
title: Trials
description: ''
okf_x_kind: simple
okf_x_model: fct_backtest_trials
okf_x_time_column: started_at
okf_x_kg_node: metric:trial_count
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(trial_id)`
* **Built on:** [fct_backtest_trials](/tables/fct_backtest_trials.md)
* **Dimensions:** `data_mode`, `stage`, `verdict`, `window_name`
* **Derived from it:** [stage_pass_rate](/metrics/stage_pass_rate.md)
