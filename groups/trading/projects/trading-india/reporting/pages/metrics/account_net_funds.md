---
title: Net funds (INR)
queries:
  - metrics/account_net_funds.sql
---

The `account_net_funds` metric, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_account_funds_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(account_net_funds) as account_net_funds
from ${metrics_account_net_funds} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=account_net_funds yFmt=num0/>

## By segment

```sql by_dim
select segment, sum(account_net_funds) as account_net_funds
from ${metrics_account_net_funds} where metric_time = (select max(metric_time) from ${metrics_account_net_funds}) and segment is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=segment y=account_net_funds swapXY=true xFmt=num0/>

