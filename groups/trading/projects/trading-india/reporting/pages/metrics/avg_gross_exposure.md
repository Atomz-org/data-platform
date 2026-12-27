---
title: Mean gross exposure per session
queries:
  - metrics/avg_gross_exposure.sql
---

The `avg_gross_exposure` metric, **unfiltered** — every row in the underlying fact counts, measured over `signal_date` from `fct_strategy_signals_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Not additive.** A `ratio over a non-additive component` cannot be rebuilt from grouped rows, so the series is shown exactly as the metric computed it, per `signal_date`.

```sql series
select metric_time, avg_gross_exposure
from ${metrics_avg_gross_exposure} order by 1
```

<LineChart data={series} x=metric_time y=avg_gross_exposure yFmt=num0/>

