---
title: Traded volume (shares)
queries:
  - metrics/traded_volume.sql
---

The `traded_volume` metric, **unfiltered** — every row in the underlying fact counts, measured over `trade_date` from `fct_daily_bars`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(traded_volume) as traded_volume
from ${metrics_traded_volume} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=traded_volume yFmt=num0/>

## By data mode

```sql by_dim
select data_mode, sum(traded_volume) as traded_volume
from ${metrics_traded_volume} where data_mode is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=data_mode y=traded_volume swapXY=true xFmt=num0/>

