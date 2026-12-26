---
title: Strategies tried
queries:
  - metrics/strategies_tried.sql
---

The `strategies_tried` metric, **unfiltered** — every row in the underlying fact counts, measured over `started_at` from `fct_backtest_trials`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Not additive.** A `count_distinct` cannot be rebuilt from grouped rows, so the series is shown exactly as the metric computed it, per `started_at`.

```sql series
select metric_time, strategies_tried
from ${metrics_strategies_tried} order by 1
```

<LineChart data={series} x=metric_time y=strategies_tried yFmt=num0/>

