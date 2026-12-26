---
title: Forecasts with a realised 10-day return (ratio component)
queries:
  - metrics/realised_count.sql
---

The `realised_count` metric, **unfiltered** — every row in the underlying fact counts, measured over `forecast_date` from `fct_model_forecasts_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(realised_count) as realised_count
from ${metrics_realised_count} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=realised_count yFmt=num0/>

## By model id

```sql by_dim
select model_id, sum(realised_count) as realised_count
from ${metrics_realised_count} where model_id is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=model_id y=realised_count swapXY=true xFmt=num0/>

