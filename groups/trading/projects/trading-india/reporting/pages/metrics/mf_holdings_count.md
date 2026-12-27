---
title: Mutual fund holdings
queries:
  - metrics/mf_holdings_count.sql
---

The `mf_holdings_count` metric, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_mf_holdings_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(mf_holdings_count) as mf_holdings_count
from ${metrics_mf_holdings_count} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=mf_holdings_count yFmt=num0/>

## By fund

```sql by_dim
select fund, sum(mf_holdings_count) as mf_holdings_count
from ${metrics_mf_holdings_count} where metric_time = (select max(metric_time) from ${metrics_mf_holdings_count}) and fund is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=fund y=mf_holdings_count swapXY=true xFmt=num0/>

