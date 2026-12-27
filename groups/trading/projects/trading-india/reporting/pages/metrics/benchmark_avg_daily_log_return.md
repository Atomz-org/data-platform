---
title: Benchmark mean daily log return
queries:
  - metrics/benchmark_avg_daily_log_return.sql
---

The `benchmark_avg_daily_log_return` metric, **unfiltered** — every row in the underlying fact counts, measured over `index_trade_date` from `fct_index_daily`, and carried as `index_log_return_sum` / `index_sessions` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(index_log_return_sum) / sum(index_sessions)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(index_log_return_sum) as index_log_return_sum, sum(index_sessions) as index_sessions, sum(index_log_return_sum) / nullif(sum(index_sessions), 0) as benchmark_avg_daily_log_return
from ${metrics_benchmark_avg_daily_log_return} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=benchmark_avg_daily_log_return yFmt=num0/>

## By index code

```sql by_dim
select index_code, sum(index_log_return_sum) / nullif(sum(index_sessions), 0) as benchmark_avg_daily_log_return
from ${metrics_benchmark_avg_daily_log_return} where index_code is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=index_code y=benchmark_avg_daily_log_return swapXY=true xFmt=num0/>

