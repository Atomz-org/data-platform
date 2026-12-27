---
title: Mean daily log return (Kite)
queries:
  - metrics/broker_avg_daily_log_return.sql
---

Group by tradingsymbol. Unadjusted closes, so a split day is in it, **unfiltered** — every row in the underlying fact counts, measured over `trade_date` from `fct_broker_prices_daily`, and carried as `broker_log_return_sum` / `broker_return_sessions` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(broker_log_return_sum) / sum(broker_return_sessions)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(broker_log_return_sum) as broker_log_return_sum, sum(broker_return_sessions) as broker_return_sessions, sum(broker_log_return_sum) / nullif(sum(broker_return_sessions), 0) as broker_avg_daily_log_return
from ${metrics_broker_avg_daily_log_return} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=broker_avg_daily_log_return yFmt=num0/>

## By tradingsymbol

```sql by_dim
select tradingsymbol, sum(broker_log_return_sum) / nullif(sum(broker_return_sessions), 0) as broker_avg_daily_log_return
from ${metrics_broker_avg_daily_log_return} where tradingsymbol is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=tradingsymbol y=broker_avg_daily_log_return swapXY=true xFmt=num0/>

