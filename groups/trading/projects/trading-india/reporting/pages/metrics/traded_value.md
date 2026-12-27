---
title: Traded value (INR)
queries:
  - metrics/traded_value.sql
---

Quantity times price over fills; group by transaction_type for buys and sells, **unfiltered** — every row in the underlying fact counts, measured over `trade_date` from `fct_broker_trades`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(traded_value) as traded_value
from ${metrics_traded_value} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=traded_value yFmt=inr/>

## By transaction type

```sql by_dim
select transaction_type, sum(traded_value) as traded_value
from ${metrics_traded_value} where transaction_type is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=transaction_type y=traded_value swapXY=true xFmt=inr/>

