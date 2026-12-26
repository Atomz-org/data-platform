---
title: Forecasts above 0.5 followed by a positive 10-day return (ratio component)
queries:
  - metrics/confident_hits.sql
---

The `confident_hits` metric, **unfiltered** — every row in the underlying fact counts, measured over `forecast_date` from `fct_model_forecasts_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(confident_hits) as confident_hits
from ${metrics_confident_hits} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=confident_hits yFmt=num0/>

## By model id

```sql by_dim
select model_id, sum(confident_hits) as confident_hits
from ${metrics_confident_hits} where model_id is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=model_id y=confident_hits swapXY=true xFmt=num0/>

