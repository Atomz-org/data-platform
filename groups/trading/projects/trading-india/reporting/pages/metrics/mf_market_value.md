---
title: Mutual fund value (INR)
queries:
  - metrics/mf_market_value.sql
---

Latest snapshot in the window; group by fund, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_mf_holdings_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(mf_market_value) as mf_market_value
from ${metrics_mf_market_value} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=mf_market_value yFmt=inr/>

## By fund

```sql by_dim
select fund, sum(mf_market_value) as mf_market_value
from ${metrics_mf_market_value} where metric_time = (select max(metric_time) from ${metrics_mf_market_value}) and fund is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=fund y=mf_market_value swapXY=true xFmt=inr/>

