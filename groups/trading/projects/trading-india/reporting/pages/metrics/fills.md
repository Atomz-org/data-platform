---
title: Fills
queries:
  - metrics/fills.sql
---

The `fills` metric, **unfiltered** — every row in the underlying fact counts, measured over `trade_date` from `fct_broker_trades`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(fills) as fills
from ${metrics_fills} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=fills yFmt=num0/>

## By transaction type

```sql by_dim
select transaction_type, sum(fills) as fills
from ${metrics_fills} where transaction_type is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=transaction_type y=fills swapXY=true xFmt=num0/>

