---
type: Table
title: fct_model_forecasts_daily
description: Walk-forward out-of-sample model probabilities with the realised 10-session
  return.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: ModelForecast
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_model_forecasts_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `forecast_id` | VARCHAR |  | (primary key) | 0.00 |
| `prob_up` | DECIMAL | probability | A probability in [0, 1] (classifier output, deflated Sharpe, PBO). Tested with `between 0 and 1`. | 1.00 |

# Concept

Instantiates [ModelForecast](/concepts/ModelForecast.md).

# Metrics

* [confident_calls](/metrics/confident_calls.md)
* [confident_hits](/metrics/confident_hits.md)
* [forecast_precision](/metrics/forecast_precision.md)
* [forecasts](/metrics/forecasts.md)
* [mean_forecast_probability](/metrics/mean_forecast_probability.md)
* [prob_up_sum](/metrics/prob_up_sum.md)
* [realised_count](/metrics/realised_count.md)
* [realised_up](/metrics/realised_up.md)
* [realised_up_rate](/metrics/realised_up_rate.md)

# Lineage

* **Upstream:** [fct_daily_bars](/tables/fct_daily_bars.md), `stg_research_ledger__model_forecasts`
* **Read by:** `report_metrics_confident_calls` (trading-science-desk), `report_metrics_confident_hits` (trading-science-desk), `report_metrics_forecast_precision` (trading-science-desk), `report_metrics_forecasts` (trading-science-desk), `report_metrics_mean_forecast_probability` (trading-science-desk), `report_metrics_prob_up_sum` (trading-science-desk), and 3 more

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
