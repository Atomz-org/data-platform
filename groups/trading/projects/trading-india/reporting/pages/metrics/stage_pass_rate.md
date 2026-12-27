---
title: Stage pass rate
queries:
  - metrics/stage_pass_rate.sql
---

The `stage_pass_rate` metric, **unfiltered** — every row in the underlying fact counts, measured over `started_at` from `fct_backtest_trials`, and carried as `passed_trials` / `trial_count` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Ratio metric.** Aggregated as `sum(passed_trials) / sum(trial_count)` at whatever grain you group by. Averaging the ratio itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(passed_trials) as passed_trials, sum(trial_count) as trial_count, sum(passed_trials) / nullif(sum(trial_count), 0) as stage_pass_rate
from ${metrics_stage_pass_rate} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=stage_pass_rate yFmt=num0/>

## By stage

```sql by_dim
select stage, sum(passed_trials) / nullif(sum(trial_count), 0) as stage_pass_rate
from ${metrics_stage_pass_rate} where stage is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=stage y=stage_pass_rate swapXY=true xFmt=num0/>

