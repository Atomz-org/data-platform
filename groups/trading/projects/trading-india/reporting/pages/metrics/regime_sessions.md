---
title: Regime sessions
queries:
  - metrics/regime_sessions.sql
---

Group by regime_label for the share of sessions in each regime, **unfiltered** — every row in the underlying fact counts, measured over `regime_date` from `fct_market_regimes_daily`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(regime_sessions) as regime_sessions
from ${metrics_regime_sessions} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=regime_sessions yFmt=num0/>

## By index code

```sql by_dim
select index_code, sum(regime_sessions) as regime_sessions
from ${metrics_regime_sessions} where index_code is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=index_code y=regime_sessions swapXY=true xFmt=num0/>

