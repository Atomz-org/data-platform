---
type: Metric
title: Precision when P(up) > 0.5
description: ''
okf_x_kind: ratio
okf_x_model: fct_model_forecasts_daily
okf_x_time_column: forecast_date
okf_x_kg_node: metric:forecast_precision
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `confident_hits` / `confident_calls` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_model_forecasts_daily](/tables/fct_model_forecasts_daily.md)
* **Dimensions:** `model_id`
* **Built from:** [confident_calls](/metrics/confident_calls.md), [confident_hits](/metrics/confident_hits.md)
