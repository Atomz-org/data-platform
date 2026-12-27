---
title: Share of orders completed
queries:
  - metrics/order_completion_rate.sql
---

The `order_completion_rate` metric, **unfiltered** — every row in the underlying fact counts, measured over `order_date` from `fct_broker_orders`, and carried as `complete_orders` / `orders_placed` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(complete_orders) / sum(orders_placed)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(complete_orders) as complete_orders, sum(orders_placed) as orders_placed, sum(complete_orders) / nullif(sum(orders_placed), 0) as order_completion_rate
from ${metrics_order_completion_rate} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=order_completion_rate yFmt=num0/>

## By status

```sql by_dim
select status, sum(complete_orders) / nullif(sum(orders_placed), 0) as order_completion_rate
from ${metrics_order_completion_rate} where status is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=status y=order_completion_rate swapXY=true xFmt=num0/>

