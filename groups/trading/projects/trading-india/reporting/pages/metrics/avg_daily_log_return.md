---
title: Mean daily log return
queries:
  - metrics/avg_daily_log_return.sql
---

Group by instrument; a mean across instruments of different volatility is not a return anyone earned, **unfiltered** — every row in the underlying fact counts, measured over `trade_date` from `fct_daily_bars`, and carried as `log_return_sum` / `sessions` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(log_return_sum) / sum(sessions)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(log_return_sum) as log_return_sum, sum(sessions) as sessions, sum(log_return_sum) / nullif(sum(sessions), 0) as avg_daily_log_return
from ${metrics_avg_daily_log_return} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=avg_daily_log_return yFmt=num0/>

## By data mode

```sql by_dim
select data_mode, sum(log_return_sum) / nullif(sum(sessions), 0) as avg_daily_log_return
from ${metrics_avg_daily_log_return} where data_mode is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=data_mode y=avg_daily_log_return swapXY=true xFmt=num0/>

