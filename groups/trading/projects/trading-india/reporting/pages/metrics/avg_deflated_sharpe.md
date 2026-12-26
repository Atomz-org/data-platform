---
title: Mean deflated Sharpe
queries:
  - metrics/avg_deflated_sharpe.sql
---

The `avg_deflated_sharpe` metric, **unfiltered** — every row in the underlying fact counts, measured over `started_at` from `fct_backtest_trials`, and carried as `deflated_sharpe_sum` / `deflated_sharpe_count` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(deflated_sharpe_sum) / sum(deflated_sharpe_count)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(deflated_sharpe_sum) as deflated_sharpe_sum, sum(deflated_sharpe_count) as deflated_sharpe_count, sum(deflated_sharpe_sum) / nullif(sum(deflated_sharpe_count), 0) as avg_deflated_sharpe
from ${metrics_avg_deflated_sharpe} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=avg_deflated_sharpe yFmt=num0/>

## By stage

```sql by_dim
select stage, sum(deflated_sharpe_sum) / nullif(sum(deflated_sharpe_count), 0) as avg_deflated_sharpe
from ${metrics_avg_deflated_sharpe} where stage is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=stage y=avg_deflated_sharpe swapXY=true xFmt=num0/>

