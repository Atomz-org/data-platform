---
title: Return on cost
queries:
  - metrics/portfolio_return_on_cost.sql
---

Unrealised P&L over cost, at the latest snapshot in the window, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_portfolio_holdings_daily`, and carried as `portfolio_unrealised_pnl` / `portfolio_cost_value` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(portfolio_unrealised_pnl) / sum(portfolio_cost_value)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(portfolio_unrealised_pnl) as portfolio_unrealised_pnl, sum(portfolio_cost_value) as portfolio_cost_value, sum(portfolio_unrealised_pnl) / nullif(sum(portfolio_cost_value), 0) as portfolio_return_on_cost
from ${metrics_portfolio_return_on_cost} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=portfolio_return_on_cost yFmt=num0/>

## By sector

```sql by_dim
select sector, sum(portfolio_unrealised_pnl) / nullif(sum(portfolio_cost_value), 0) as portfolio_return_on_cost
from ${metrics_portfolio_return_on_cost} where sector is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=sector y=portfolio_return_on_cost swapXY=true xFmt=num0/>

