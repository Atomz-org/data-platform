---
title: Mean trial Sharpe (per strategy)
queries:
  - metrics/avg_trial_sharpe.sql
---

Group by strategy. Averaging Sharpe ratios across strategies is not a portfolio Sharpe, **unfiltered** — every row in the underlying fact counts, measured over `started_at` from `fct_backtest_trials`, and carried as `sharpe_sum` / `sharpe_count` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(sharpe_sum) / sum(sharpe_count)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(sharpe_sum) as sharpe_sum, sum(sharpe_count) as sharpe_count, sum(sharpe_sum) / nullif(sum(sharpe_count), 0) as avg_trial_sharpe
from ${metrics_avg_trial_sharpe} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=avg_trial_sharpe yFmt=num0/>

## By stage

```sql by_dim
select stage, sum(sharpe_sum) / nullif(sum(sharpe_count), 0) as avg_trial_sharpe
from ${metrics_avg_trial_sharpe} where stage is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=stage y=avg_trial_sharpe swapXY=true xFmt=num0/>

