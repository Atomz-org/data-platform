---
title: Forecasts (ratio component)
queries:
  - metrics/forecasts.sql
---

The `forecasts` metric, **unfiltered** — every row in the underlying fact counts, measured over `forecast_date` from `fct_model_forecasts_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(forecasts) as forecasts
from ${metrics_forecasts} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=forecasts yFmt=num0/>

## By model id

```sql by_dim
select model_id, sum(forecasts) as forecasts
from ${metrics_forecasts} where model_id is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=model_id y=forecasts swapXY=true xFmt=num0/>

