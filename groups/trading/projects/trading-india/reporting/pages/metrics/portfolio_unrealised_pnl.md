---
title: Unrealised P&L (INR)
queries:
  - metrics/portfolio_unrealised_pnl.sql
---

The `portfolio_unrealised_pnl` metric, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_portfolio_holdings_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(portfolio_unrealised_pnl) as portfolio_unrealised_pnl
from ${metrics_portfolio_unrealised_pnl} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=portfolio_unrealised_pnl yFmt=inr/>

## By sector

```sql by_dim
select sector, sum(portfolio_unrealised_pnl) as portfolio_unrealised_pnl
from ${metrics_portfolio_unrealised_pnl} where metric_time = (select max(metric_time) from ${metrics_portfolio_unrealised_pnl}) and sector is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=sector y=portfolio_unrealised_pnl swapXY=true xFmt=inr/>

