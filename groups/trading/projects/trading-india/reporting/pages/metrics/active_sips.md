---
title: Active SIPs
queries:
  - metrics/active_sips.sql
---

The `active_sips` metric, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_mf_sips_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(active_sips) as active_sips
from ${metrics_active_sips} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=active_sips yFmt=num0/>

## By status

```sql by_dim
select status, sum(active_sips) as active_sips
from ${metrics_active_sips} where metric_time = (select max(metric_time) from ${metrics_active_sips}) and status is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=status y=active_sips swapXY=true xFmt=num0/>

