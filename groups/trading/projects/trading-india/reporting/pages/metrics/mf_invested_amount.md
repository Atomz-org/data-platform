---
title: Mutual fund orders completed (INR)
queries:
  - metrics/mf_invested_amount.sql
---

Completed orders' amounts; group by transaction_type for purchases and redemptions, **unfiltered** — every row in the underlying fact counts, measured over `order_date` from `fct_mf_orders`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(mf_invested_amount) as mf_invested_amount
from ${metrics_mf_invested_amount} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=mf_invested_amount yFmt=num0/>

## By status

```sql by_dim
select status, sum(mf_invested_amount) as mf_invested_amount
from ${metrics_mf_invested_amount} where status is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=status y=mf_invested_amount swapXY=true xFmt=num0/>

