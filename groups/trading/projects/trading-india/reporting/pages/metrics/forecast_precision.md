---
title: Precision when P(up) > 0.5
queries:
  - metrics/forecast_precision.sql
---

The `forecast_precision` metric, **unfiltered** — every row in the underlying fact counts, measured over `forecast_date` from `fct_model_forecasts_daily`, and carried as `confident_hits` / `confident_calls` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(confident_hits) / sum(confident_calls)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(confident_hits) as confident_hits, sum(confident_calls) as confident_calls, sum(confident_hits) / nullif(sum(confident_calls), 0) as forecast_precision
from ${metrics_forecast_precision} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=forecast_precision yFmt=num0/>

## By model id

```sql by_dim
select model_id, sum(confident_hits) / nullif(sum(confident_calls), 0) as forecast_precision
from ${metrics_forecast_precision} where model_id is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=model_id y=forecast_precision swapXY=true xFmt=num0/>

