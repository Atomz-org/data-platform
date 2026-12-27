---
type: Metric
title: Mean gross exposure per session
description: ''
okf_x_kind: ratio
okf_x_model: fct_strategy_signals_daily
okf_x_time_column: signal_date
okf_x_kg_node: metric:avg_gross_exposure
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `gross_weight_sum` / `signal_sessions` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_strategy_signals_daily](/tables/fct_strategy_signals_daily.md)
* **Dimensions:** `sector`
* **Built from:** [gross_weight_sum](/metrics/gross_weight_sum.md), [signal_sessions](/metrics/signal_sessions.md)
