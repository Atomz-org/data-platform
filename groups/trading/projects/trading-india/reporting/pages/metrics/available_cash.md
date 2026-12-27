---
title: Available cash (INR)
queries:
  - metrics/available_cash.sql
---

Latest snapshot in the window; group by segment, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_account_funds_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(available_cash) as available_cash
from ${metrics_available_cash} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=available_cash yFmt=inr/>

## By segment

```sql by_dim
select segment, sum(available_cash) as available_cash
from ${metrics_available_cash} where metric_time = (select max(metric_time) from ${metrics_available_cash}) and segment is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=segment y=available_cash swapXY=true xFmt=inr/>

