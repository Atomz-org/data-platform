---
title: Kite sessions with a return
queries:
  - metrics/broker_return_sessions.sql
---

The `broker_return_sessions` metric, **unfiltered** — every row in the underlying fact counts, measured over `trade_date` from `fct_broker_prices_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(broker_return_sessions) as broker_return_sessions
from ${metrics_broker_return_sessions} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=broker_return_sessions yFmt=num0/>

## By tradingsymbol

```sql by_dim
select tradingsymbol, sum(broker_return_sessions) as broker_return_sessions
from ${metrics_broker_return_sessions} where tradingsymbol is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=tradingsymbol y=broker_return_sessions swapXY=true xFmt=num0/>

