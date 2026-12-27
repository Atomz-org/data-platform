---
title: News headlines
queries:
  - metrics/news_items.sql
---

Headlines at the latest snapshot in the window; group by tradingsymbol, **unfiltered** — every row in the underlying fact counts, measured over `snapshot_date` from `fct_stock_news`. Defined once in the dbt semantic layer and compiled to `queries/metrics/` — this page does not restate it.

```sql series
select metric_time, sum(news_items) as news_items
from ${metrics_news_items} group by 1 order by 1
```

<LineChart data={series} x=metric_time y=news_items yFmt=num0/>

## By tradingsymbol

```sql by_dim
select tradingsymbol, sum(news_items) as news_items
from ${metrics_news_items} where metric_time = (select max(metric_time) from ${metrics_news_items}) and tradingsymbol is not null group by 1 order by 2 desc
```

<BarChart data={by_dim} x=tradingsymbol y=news_items swapXY=true xFmt=num0/>

