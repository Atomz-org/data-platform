---
title: Kite log return sum
queries:
  - metrics/broker_log_return_sum.sql
---

The `broker_log_return_sum` metric, **unfiltered** — every row in the underlying fact counts, measured over `trade_date` from `fct_broker_prices_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(broker_log_return_sum) as broker_log_return_sum
from ${metrics_broker_log_return_sum} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=broker_log_return_sum yFmt=num0/>

## By tradingsymbol

```sql by_dim
select tradingsymbol, sum(broker_log_return_sum) as broker_log_return_sum
from ${metrics_broker_log_return_sum} where tradingsymbol is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=tradingsymbol y=broker_log_return_sum swapXY=true xFmt=num0/>

