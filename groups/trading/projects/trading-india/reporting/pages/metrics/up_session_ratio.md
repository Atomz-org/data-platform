---
title: Share of up sessions
queries:
  - metrics/up_session_ratio.sql
---

The `up_session_ratio` metric, **unfiltered** — every row in the underlying fact counts, measured over `trade_date` from `fct_daily_bars`, and carried as `up_sessions` / `sessions` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(up_sessions) / sum(sessions)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(up_sessions) as up_sessions, sum(sessions) as sessions, sum(up_sessions) / nullif(sum(sessions), 0) as up_session_ratio
from ${metrics_up_session_ratio} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=up_session_ratio yFmt=num0/>

## By data mode

```sql by_dim
select data_mode, sum(up_sessions) / nullif(sum(sessions), 0) as up_session_ratio
from ${metrics_up_session_ratio} where data_mode is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=data_mode y=up_session_ratio swapXY=true xFmt=num0/>

