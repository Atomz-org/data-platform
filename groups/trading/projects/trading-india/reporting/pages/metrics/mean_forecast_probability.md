---
title: Mean forecast P(up)
queries:
  - metrics/mean_forecast_probability.sql
---

The `mean_forecast_probability` metric, **unfiltered** — every row in the underlying fact counts, measured over `forecast_date` from `fct_model_forecasts_daily`, and carried as `prob_up_sum` / `forecasts` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(prob_up_sum) / sum(forecasts)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(prob_up_sum) as prob_up_sum, sum(forecasts) as forecasts, sum(prob_up_sum) / nullif(sum(forecasts), 0) as mean_forecast_probability
from ${metrics_mean_forecast_probability} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=mean_forecast_probability yFmt=num0/>

## By model id

```sql by_dim
select model_id, sum(prob_up_sum) / nullif(sum(forecasts), 0) as mean_forecast_probability
from ${metrics_mean_forecast_probability} where model_id is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=model_id y=mean_forecast_probability swapXY=true xFmt=num0/>

