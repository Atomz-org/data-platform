---
title: Mutual fund orders
queries:
  - metrics/mf_orders_count.sql
---

The `mf_orders_count` metric, **unfiltered** — every row in the underlying fact counts, measured over `order_date` from `fct_mf_orders`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(mf_orders_count) as mf_orders_count
from ${metrics_mf_orders_count} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=mf_orders_count yFmt=num0/>

## By status

```sql by_dim
select status, sum(mf_orders_count) as mf_orders_count
from ${metrics_mf_orders_count} where status is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=status y=mf_orders_count swapXY=true xFmt=num0/>

