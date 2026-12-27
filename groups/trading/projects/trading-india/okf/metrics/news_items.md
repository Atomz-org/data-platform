---
type: Metric
title: News headlines
description: Headlines at the latest snapshot in the window; group by tradingsymbol.
okf_x_kind: simple
okf_x_model: fct_stock_news
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:news_items
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(news_id)`
* **Built on:** [fct_stock_news](/tables/fct_stock_news.md)
* **Dimensions:** `news_source`, `tradingsymbol`
