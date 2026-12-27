---
title: Mean dividend yield
queries:
  - metrics/mean_dividend_yield.sql
---

The `mean_dividend_yield` metric, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_stock_fundamentals_daily`, and carried as `mean_dividend_yield__sum` / `mean_dividend_yield__count` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Average.** Aggregated as `sum(mean_dividend_yield__sum) / sum(mean_dividend_yield__count)` at whatever grain you group by. Averaging the average itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(mean_dividend_yield__sum) as mean_dividend_yield__sum, sum(mean_dividend_yield__count) as mean_dividend_yield__count, sum(mean_dividend_yield__sum) / nullif(sum(mean_dividend_yield__count), 0) as mean_dividend_yield
from ${metrics_mean_dividend_yield} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=mean_dividend_yield yFmt=num0/>

## By desk sector

```sql by_dim
select desk_sector, sum(mean_dividend_yield__sum) / nullif(sum(mean_dividend_yield__count), 0) as mean_dividend_yield
from ${metrics_mean_dividend_yield} where desk_sector is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=desk_sector y=mean_dividend_yield swapXY=true xFmt=num0/>

