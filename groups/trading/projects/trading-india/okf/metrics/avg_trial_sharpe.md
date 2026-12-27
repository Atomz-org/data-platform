---
type: Metric
title: Mean trial Sharpe (per strategy)
description: Group by strategy. Averaging Sharpe ratios across strategies is not a
  portfolio Sharpe.
okf_x_kind: ratio
okf_x_model: fct_backtest_trials
okf_x_time_column: started_at
okf_x_kg_node: metric:avg_trial_sharpe
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `sharpe_sum` / `sharpe_count` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_backtest_trials](/tables/fct_backtest_trials.md)
* **Dimensions:** `data_mode`, `stage`, `verdict`, `window_name`
* **Built from:** [sharpe_count](/metrics/sharpe_count.md), [sharpe_sum](/metrics/sharpe_sum.md)
