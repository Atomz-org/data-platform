---
title: Trials run
queries:
  - metrics/trials.sql
---

The `trials` metric, **unfiltered** — every row in the underlying fact counts, measured over `started_at` from `fct_backtest_trials`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(trials) as trials
from ${metrics_trials} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=trials yFmt=num0/>

## By stage

```sql by_dim
select stage, sum(trials) as trials
from ${metrics_trials} where stage is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=stage y=trials swapXY=true xFmt=num0/>

