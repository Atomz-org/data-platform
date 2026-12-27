---
title: Companies with fundamentals
queries:
  - metrics/companies_with_fundamentals.sql
---

The `companies_with_fundamentals` metric, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_stock_fundamentals_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Not additive.** A `count_distinct` cannot be rebuilt from grouped rows, so the series is shown exactly as the metric computed it, per `snapshot_date`.

```sql series
select metric_time, companies_with_fundamentals
from ${metrics_companies_with_fundamentals} order by 1
```

<LineChart data={series} x=metric_time y=companies_with_fundamentals yFmt=num0/>

