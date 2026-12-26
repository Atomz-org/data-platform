---
title: Sum of trial Sharpe ratios (ratio component)
queries:
  - metrics/sharpe_sum.sql
---

The `sharpe_sum` metric, **unfiltered** — every row in the underlying fact counts, measured over `started_at` from `fct_backtest_trials`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(sharpe_sum) as sharpe_sum
from ${metrics_sharpe_sum} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=sharpe_sum yFmt=num0/>

## By stage

```sql by_dim
select stage, sum(sharpe_sum) as sharpe_sum
from ${metrics_sharpe_sum} where stage is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=stage y=sharpe_sum swapXY=true xFmt=num0/>

