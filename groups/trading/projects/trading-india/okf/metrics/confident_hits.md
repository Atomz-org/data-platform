---
type: Metric
title: Calls above 0.5 that rose in 10 days
description: ''
okf_x_kind: simple
okf_x_model: fct_model_forecasts_daily
okf_x_time_column: forecast_date
okf_x_kg_node: metric:confident_hits
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(case when prob_up > 0.5 and realised_ret_10d > 0 then 1 else 0 end)`
* **Built on:** [fct_model_forecasts_daily](/tables/fct_model_forecasts_daily.md)
* **Dimensions:** `model_id`
* **Derived from it:** [forecast_precision](/metrics/forecast_precision.md)
