---
title: Completed orders
queries:
  - metrics/complete_orders.sql
---

The `complete_orders` metric, **unfiltered** — every row in the underlying fact counts, measured over `order_date` from `fct_broker_orders`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(complete_orders) as complete_orders
from ${metrics_complete_orders} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=complete_orders yFmt=num0/>

## By status

```sql by_dim
select status, sum(complete_orders) as complete_orders
from ${metrics_complete_orders} where status is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=status y=complete_orders swapXY=true xFmt=num0/>

