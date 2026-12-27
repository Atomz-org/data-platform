---
type: Metric
title: Forecasts
description: ''
okf_x_kind: simple
okf_x_model: fct_model_forecasts_daily
okf_x_time_column: forecast_date
okf_x_kg_node: metric:forecasts
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(forecast_id)`
* **Built on:** [fct_model_forecasts_daily](/tables/fct_model_forecasts_daily.md)
* **Dimensions:** `model_id`
* **Derived from it:** [mean_forecast_probability](/metrics/mean_forecast_probability.md)
