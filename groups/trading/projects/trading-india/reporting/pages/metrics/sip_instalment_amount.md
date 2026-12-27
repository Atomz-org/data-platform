---
title: Active SIP instalments (INR)
queries:
  - metrics/sip_instalment_amount.sql
---

Latest snapshot in the window; group by frequency, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_mf_sips_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(sip_instalment_amount) as sip_instalment_amount
from ${metrics_sip_instalment_amount} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=sip_instalment_amount yFmt=inr/>

## By status

```sql by_dim
select status, sum(sip_instalment_amount) as sip_instalment_amount
from ${metrics_sip_instalment_amount} where metric_time = (select max(metric_time) from ${metrics_sip_instalment_amount}) and status is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=status y=sip_instalment_amount swapXY=true xFmt=inr/>

