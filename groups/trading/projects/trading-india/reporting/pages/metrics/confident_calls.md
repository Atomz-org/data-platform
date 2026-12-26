---
title: Forecasts above 0.5 with a realised 10-day return (ratio component)
queries:
  - metrics/confident_calls.sql
---

The `confident_calls` metric, **unfiltered** — every row in the underlying fact counts, measured over `forecast_date` from `fct_model_forecasts_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(confident_calls) as confident_calls
from ${metrics_confident_calls} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=confident_calls yFmt=num0/>

## By model id

```sql by_dim
select model_id, sum(confident_calls) as confident_calls
from ${metrics_confident_calls} where model_id is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=model_id y=confident_calls swapXY=true xFmt=num0/>

