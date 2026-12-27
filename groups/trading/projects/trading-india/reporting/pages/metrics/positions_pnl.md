---
title: Positions P&L (INR)
queries:
  - metrics/positions_pnl.sql
---

The `positions_pnl` metric, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_portfolio_positions_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(positions_pnl) as positions_pnl
from ${metrics_positions_pnl} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=positions_pnl yFmt=inr/>

## By product

```sql by_dim
select product, sum(positions_pnl) as positions_pnl
from ${metrics_positions_pnl} where metric_time = (select max(metric_time) from ${metrics_positions_pnl}) and product is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=product y=positions_pnl swapXY=true xFmt=inr/>

