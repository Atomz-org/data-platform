---
title: GTTs
queries:
  - metrics/gtt_count.sql
---

Latest snapshot in the window; group by status, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_gtt_triggers_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(gtt_count) as gtt_count
from ${metrics_gtt_count} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=gtt_count yFmt=num0/>

## By status

```sql by_dim
select status, sum(gtt_count) as gtt_count
from ${metrics_gtt_count} where metric_time = (select max(metric_time) from ${metrics_gtt_count}) and status is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=status y=gtt_count swapXY=true xFmt=num0/>

