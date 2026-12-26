---
title: Passed trials (ratio component)
queries:
  - metrics/passed_trials.sql
---

The `passed_trials` metric, **unfiltered** — every row in the underlying fact counts, measured over `started_at` from `fct_backtest_trials`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(passed_trials) as passed_trials
from ${metrics_passed_trials} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=passed_trials yFmt=num0/>

## By stage

```sql by_dim
select stage, sum(passed_trials) as passed_trials
from ${metrics_passed_trials} where stage is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=stage y=passed_trials swapXY=true xFmt=num0/>

