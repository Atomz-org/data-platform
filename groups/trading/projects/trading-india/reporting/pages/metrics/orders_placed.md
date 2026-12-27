---
title: Orders
queries:
  - metrics/orders_placed.sql
---

Orders the holder placed, by order date; group by status or transaction_type, **unfiltered** — every row in the underlying fact counts, measured over `order_date` from `fct_broker_orders`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(orders_placed) as orders_placed
from ${metrics_orders_placed} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=orders_placed yFmt=num0/>

## By status

```sql by_dim
select status, sum(orders_placed) as orders_placed
from ${metrics_orders_placed} where status is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=status y=orders_placed swapXY=true xFmt=num0/>

