---
title: Sum of forecast probabilities (ratio component)
queries:
  - metrics/prob_up_sum.sql
---

The `prob_up_sum` metric, **unfiltered** — every row in the underlying fact counts, measured over `forecast_date` from `fct_model_forecasts_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(prob_up_sum) as prob_up_sum
from ${metrics_prob_up_sum} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=prob_up_sum yFmt=num0/>

## By model id

```sql by_dim
select model_id, sum(prob_up_sum) as prob_up_sum
from ${metrics_prob_up_sum} where model_id is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=model_id y=prob_up_sum swapXY=true xFmt=num0/>

