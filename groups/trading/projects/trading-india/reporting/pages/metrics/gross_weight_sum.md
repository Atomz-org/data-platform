---
title: Sum of gross target weights (ratio component)
queries:
  - metrics/gross_weight_sum.sql
---

The `gross_weight_sum` metric, **unfiltered** — every row in the underlying fact counts, measured over `signal_date` from `fct_strategy_signals_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(gross_weight_sum) as gross_weight_sum
from ${metrics_gross_weight_sum} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=gross_weight_sum yFmt=num0/>

## By sector

```sql by_dim
select sector, sum(gross_weight_sum) as gross_weight_sum
from ${metrics_gross_weight_sum} where sector is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=sector y=gross_weight_sum swapXY=true xFmt=num0/>

