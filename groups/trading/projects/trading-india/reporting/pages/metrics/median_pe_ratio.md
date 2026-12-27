---
title: Median P/E
queries:
  - metrics/median_pe_ratio.sql
---

Median trailing P/E of the companies with fundamentals; group by desk_sector, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_stock_fundamentals_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Not additive.** A `median` cannot be rebuilt from grouped rows, so the series is shown exactly as the metric computed it, per `snapshot_date`.

```sql series
select metric_time, median_pe_ratio
from ${metrics_median_pe_ratio} order by 1
```

<LineChart data={series} x=metric_time y=median_pe_ratio yFmt=num0/>

