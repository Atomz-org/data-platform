---
title: Forecasts followed by a positive 10-day return (ratio component)
queries:
  - metrics/realised_up.sql
---

The `realised_up` metric, **unfiltered** — every row in the underlying fact counts, measured over `forecast_date` from `fct_model_forecasts_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(realised_up) as realised_up
from ${metrics_realised_up} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=realised_up yFmt=num0/>

## By model id

```sql by_dim
select model_id, sum(realised_up) as realised_up
from ${metrics_realised_up} where model_id is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=model_id y=realised_up swapXY=true xFmt=num0/>

