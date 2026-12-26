---
title: Portfolio cost (INR)
queries:
  - metrics/portfolio_cost_value.sql
---

The `portfolio_cost_value` metric, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_portfolio_holdings_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(portfolio_cost_value) as portfolio_cost_value
from ${metrics_portfolio_cost_value} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=portfolio_cost_value yFmt=inr/>

## By sector

```sql by_dim
select sector, sum(portfolio_cost_value) as portfolio_cost_value
from ${metrics_portfolio_cost_value} where metric_time = (select max(metric_time) from ${metrics_portfolio_cost_value}) and sector is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=sector y=portfolio_cost_value swapXY=true xFmt=inr/>

