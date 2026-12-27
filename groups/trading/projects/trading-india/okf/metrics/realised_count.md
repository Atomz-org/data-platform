---
type: Metric
title: Forecasts with a realised 10-day return
description: ''
okf_x_kind: simple
okf_x_model: fct_model_forecasts_daily
okf_x_time_column: forecast_date
okf_x_kg_node: metric:realised_count
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(case when realised_ret_10d is not null then 1 else 0 end)`
* **Built on:** [fct_model_forecasts_daily](/tables/fct_model_forecasts_daily.md)
* **Dimensions:** `model_id`
* **Derived from it:** [realised_up_rate](/metrics/realised_up_rate.md)
