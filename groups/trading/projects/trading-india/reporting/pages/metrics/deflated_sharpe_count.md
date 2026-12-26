---
title: Trials with a deflated Sharpe ratio (ratio component)
queries:
  - metrics/deflated_sharpe_count.sql
---

The `deflated_sharpe_count` metric, **unfiltered** — every row in the underlying fact counts, measured over `started_at` from `fct_backtest_trials`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(deflated_sharpe_count) as deflated_sharpe_count
from ${metrics_deflated_sharpe_count} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=deflated_sharpe_count yFmt=num0/>

## By stage

```sql by_dim
select stage, sum(deflated_sharpe_count) as deflated_sharpe_count
from ${metrics_deflated_sharpe_count} where stage is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=stage y=deflated_sharpe_count swapXY=true xFmt=num0/>

