---
title: Mean squared daily log return
queries:
  - metrics/mean_squared_log_return.sql
---

The `mean_squared_log_return` metric, **unfiltered** — every row in the underlying fact counts, measured over `trade_date` from `fct_daily_bars`, and carried as `log_return_sq_sum` / `sessions` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(log_return_sq_sum) / sum(sessions)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(log_return_sq_sum) as log_return_sq_sum, sum(sessions) as sessions, sum(log_return_sq_sum) / nullif(sum(sessions), 0) as mean_squared_log_return
from ${metrics_mean_squared_log_return} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=mean_squared_log_return yFmt=num0/>

## By data mode

```sql by_dim
select data_mode, sum(log_return_sq_sum) / nullif(sum(sessions), 0) as mean_squared_log_return
from ${metrics_mean_squared_log_return} where data_mode is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=data_mode y=mean_squared_log_return swapXY=true xFmt=num0/>

