---
title: Sum of squared daily log returns (ratio component)
queries:
  - metrics/log_return_sq_sum.sql
---

The `log_return_sq_sum` metric, **unfiltered** — every row in the underlying fact counts, measured over `trade_date` from `fct_daily_bars`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(log_return_sq_sum) as log_return_sq_sum
from ${metrics_log_return_sq_sum} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=log_return_sq_sum yFmt=num0/>

## By data mode

```sql by_dim
select data_mode, sum(log_return_sq_sum) as log_return_sq_sum
from ${metrics_log_return_sq_sum} where data_mode is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=data_mode y=log_return_sq_sum swapXY=true xFmt=num0/>

