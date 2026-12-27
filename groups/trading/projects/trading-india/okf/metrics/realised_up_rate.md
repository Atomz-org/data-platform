---
type: Metric
title: Realised up rate (10 sessions)
description: ''
okf_x_kind: ratio
okf_x_model: fct_model_forecasts_daily
okf_x_time_column: forecast_date
okf_x_kg_node: metric:realised_up_rate
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `realised_up` / `realised_count` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_model_forecasts_daily](/tables/fct_model_forecasts_daily.md)
* **Dimensions:** `model_id`
* **Built from:** [realised_count](/metrics/realised_count.md), [realised_up](/metrics/realised_up.md)
