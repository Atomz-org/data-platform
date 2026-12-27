---
type: Metric
title: Mean forecast P(up)
description: ''
okf_x_kind: ratio
okf_x_model: fct_model_forecasts_daily
okf_x_time_column: forecast_date
okf_x_kg_node: metric:mean_forecast_probability
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `prob_up_sum` / `forecasts` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_model_forecasts_daily](/tables/fct_model_forecasts_daily.md)
* **Dimensions:** `model_id`
* **Built from:** [forecasts](/metrics/forecasts.md), [prob_up_sum](/metrics/prob_up_sum.md)
