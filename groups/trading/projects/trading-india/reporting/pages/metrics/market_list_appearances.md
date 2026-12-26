---
title: Market list appearances
queries:
  - metrics/market_list_appearances.sql
---

Rows on IndianAPI's market lists at the latest snapshot; group by list_name or tool, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_market_movers_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(market_list_appearances) as market_list_appearances
from ${metrics_market_list_appearances} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=market_list_appearances yFmt=num0/>

## By tool

```sql by_dim
select tool, sum(market_list_appearances) as market_list_appearances
from ${metrics_market_list_appearances} where metric_time = (select max(metric_time) from ${metrics_market_list_appearances}) and tool is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=tool y=market_list_appearances swapXY=true xFmt=num0/>

