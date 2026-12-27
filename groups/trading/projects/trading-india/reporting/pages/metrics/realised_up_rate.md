---
title: Realised up rate (10 sessions)
queries:
  - metrics/realised_up_rate.sql
---

The `realised_up_rate` metric, **unfiltered** — every row in the underlying fact counts, measured over `forecast_date` from `fct_model_forecasts_daily`, and carried as `realised_up` / `realised_count` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(realised_up) / sum(realised_count)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(realised_up) as realised_up, sum(realised_count) as realised_count, sum(realised_up) / nullif(sum(realised_count), 0) as realised_up_rate
from ${metrics_realised_up_rate} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=realised_up_rate yFmt=num0/>

## By model id

```sql by_dim
select model_id, sum(realised_up) / nullif(sum(realised_count), 0) as realised_up_rate
from ${metrics_realised_up_rate} where model_id is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=model_id y=realised_up_rate swapXY=true xFmt=num0/>

