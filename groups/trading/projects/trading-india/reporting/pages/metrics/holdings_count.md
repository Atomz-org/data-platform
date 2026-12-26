---
title: Holdings
queries:
  - metrics/holdings_count.sql
---

The `holdings_count` metric, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_portfolio_holdings_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(holdings_count) as holdings_count
from ${metrics_holdings_count} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=holdings_count yFmt=num0/>

## By sector

```sql by_dim
select sector, sum(holdings_count) as holdings_count
from ${metrics_holdings_count} where metric_time = (select max(metric_time) from ${metrics_holdings_count}) and sector is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=sector y=holdings_count swapXY=true xFmt=num0/>

