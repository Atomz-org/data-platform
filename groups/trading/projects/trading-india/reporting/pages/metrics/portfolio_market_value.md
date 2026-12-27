---
title: Portfolio market value (INR)
queries:
  - metrics/portfolio_market_value.sql
---

Latest snapshot in the window; group by sector for exposure, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_portfolio_holdings_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(portfolio_market_value) as portfolio_market_value
from ${metrics_portfolio_market_value} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=portfolio_market_value yFmt=inr/>

## By sector

```sql by_dim
select sector, sum(portfolio_market_value) as portfolio_market_value
from ${metrics_portfolio_market_value} where metric_time = (select max(metric_time) from ${metrics_portfolio_market_value}) and sector is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=sector y=portfolio_market_value swapXY=true xFmt=inr/>

