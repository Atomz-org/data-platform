---
title: Up sessions (ratio component)
queries:
  - metrics/up_sessions.sql
---

The `up_sessions` metric, **unfiltered** — every row in the underlying fact counts, measured over `trade_date` from `fct_daily_bars`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(up_sessions) as up_sessions
from ${metrics_up_sessions} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=up_sessions yFmt=num0/>

## By data mode

```sql by_dim
select data_mode, sum(up_sessions) as up_sessions
from ${metrics_up_sessions} where data_mode is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=data_mode y=up_sessions swapXY=true xFmt=num0/>

