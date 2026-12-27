---
title: Mutual fund cost (INR)
queries:
  - metrics/mf_cost_value.sql
---

The `mf_cost_value` metric, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_mf_holdings_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(mf_cost_value) as mf_cost_value
from ${metrics_mf_cost_value} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=mf_cost_value yFmt=inr/>

## By fund

```sql by_dim
select fund, sum(mf_cost_value) as mf_cost_value
from ${metrics_mf_cost_value} where metric_time = (select max(metric_time) from ${metrics_mf_cost_value}) and fund is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=fund y=mf_cost_value swapXY=true xFmt=inr/>

