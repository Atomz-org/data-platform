---
title: Trials (ratio component)
queries:
  - metrics/trial_count.sql
---

The `trial_count` metric, **unfiltered** — every row in the underlying fact counts, measured over `started_at` from `fct_backtest_trials`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(trial_count) as trial_count
from ${metrics_trial_count} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=trial_count yFmt=num0/>

## By stage

```sql by_dim
select stage, sum(trial_count) as trial_count
from ${metrics_trial_count} where stage is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=stage y=trial_count swapXY=true xFmt=num0/>

