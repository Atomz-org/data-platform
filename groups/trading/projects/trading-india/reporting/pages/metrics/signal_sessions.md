---
title: Sessions with a signal (ratio component)
queries:
  - metrics/signal_sessions.sql
---

The `signal_sessions` metric, **unfiltered** — every row in the underlying fact counts, measured over `signal_date` from `fct_strategy_signals_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Not additive.** A `count_distinct` cannot be rebuilt from grouped rows, so the series is shown exactly as the metric computed it, per `signal_date`.

```sql series
select metric_time, signal_sessions
from ${metrics_signal_sessions} order by 1
```

<LineChart data={series} x=metric_time y=signal_sessions yFmt=num0/>

