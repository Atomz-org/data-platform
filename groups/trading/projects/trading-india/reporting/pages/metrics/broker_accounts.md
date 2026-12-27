---
title: Kite accounts
queries:
  - metrics/broker_accounts.sql
---

The `broker_accounts` metric, **unfiltered** — every row in the underlying fact counts, measured over `as_of_date` from `dim_broker_accounts`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Not additive.** A `count_distinct` cannot be rebuilt from grouped rows, so the series is shown exactly as the metric computed it, per `as_of_date`.

```sql series
select metric_time, broker_accounts
from ${metrics_broker_accounts} order by 1
```

<LineChart data={series} x=metric_time y=broker_accounts yFmt=num0/>

