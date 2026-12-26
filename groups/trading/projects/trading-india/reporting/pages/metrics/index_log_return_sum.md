---
title: Sum of benchmark daily log returns (ratio component)
queries:
  - metrics/index_log_return_sum.sql
---

The `index_log_return_sum` metric, **unfiltered** — every row in the underlying fact counts, measured over `index_trade_date` from `fct_index_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(index_log_return_sum) as index_log_return_sum
from ${metrics_index_log_return_sum} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=index_log_return_sum yFmt=num0/>

## By index code

```sql by_dim
select index_code, sum(index_log_return_sum) as index_log_return_sum
from ${metrics_index_log_return_sum} where index_code is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=index_code y=index_log_return_sum swapXY=true xFmt=num0/>

