---
title: Benchmark sessions (ratio component)
queries:
  - metrics/index_sessions.sql
---

The `index_sessions` metric, **unfiltered** — every row in the underlying fact counts, measured over `index_trade_date` from `fct_index_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(index_sessions) as index_sessions
from ${metrics_index_sessions} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=index_sessions yFmt=num0/>

## By index code

```sql by_dim
select index_code, sum(index_sessions) as index_sessions
from ${metrics_index_sessions} where index_code is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=index_code y=index_sessions swapXY=true xFmt=num0/>

