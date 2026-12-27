---
title: Mean move of listed stocks
queries:
  - metrics/mean_listed_percent_change.sql
---

The `mean_listed_percent_change` metric, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_market_movers_daily`, and carried as `mean_listed_percent_change__sum` / `mean_listed_percent_change__count` so it re-divides correctly at any grain. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

> **Average.** Aggregated as `sum(mean_listed_percent_change__sum) / sum(mean_listed_percent_change__count)` at whatever grain you group by. Averaging the average itself gives a different — and wrong — answer.

```sql series
select metric_time, sum(mean_listed_percent_change__sum) as mean_listed_percent_change__sum, sum(mean_listed_percent_change__count) as mean_listed_percent_change__count, sum(mean_listed_percent_change__sum) / nullif(sum(mean_listed_percent_change__count), 0) as mean_listed_percent_change
from ${metrics_mean_listed_percent_change} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=mean_listed_percent_change yFmt=num0/>

## By tool

```sql by_dim
select tool, sum(mean_listed_percent_change__sum) / nullif(sum(mean_listed_percent_change__count), 0) as mean_listed_percent_change
from ${metrics_mean_listed_percent_change} where tool is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=tool y=mean_listed_percent_change swapXY=true xFmt=num0/>

