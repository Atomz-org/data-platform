---
title: Open positions
queries:
  - metrics/open_positions.sql
---

The `open_positions` metric, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_portfolio_positions_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(open_positions) as open_positions
from ${metrics_open_positions} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=open_positions yFmt=num0/>

## By product

```sql by_dim
select product, sum(open_positions) as open_positions
from ${metrics_open_positions} where metric_time = (select max(metric_time) from ${metrics_open_positions}) and product is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=product y=open_positions swapXY=true xFmt=num0/>

