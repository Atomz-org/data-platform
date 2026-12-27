---
title: Filled order value (INR)
queries:
  - metrics/filled_order_value.sql
---

The `filled_order_value` metric, **unfiltered** — every row in the underlying fact counts, measured over `order_date` from `fct_broker_orders`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(filled_order_value) as filled_order_value
from ${metrics_filled_order_value} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=filled_order_value yFmt=inr/>

## By status

```sql by_dim
select status, sum(filled_order_value) as filled_order_value
from ${metrics_filled_order_value} where status is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=status y=filled_order_value swapXY=true xFmt=inr/>

