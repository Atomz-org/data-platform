---
type: Metric
title: Stage pass rate
description: ''
okf_x_kind: ratio
okf_x_model: fct_backtest_trials
okf_x_time_column: started_at
okf_x_kg_node: metric:stage_pass_rate
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `passed_trials` / `trial_count` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_backtest_trials](/tables/fct_backtest_trials.md)
* **Dimensions:** `data_mode`, `stage`, `verdict`, `window_name`
* **Built from:** [passed_trials](/metrics/passed_trials.md), [trial_count](/metrics/trial_count.md)
