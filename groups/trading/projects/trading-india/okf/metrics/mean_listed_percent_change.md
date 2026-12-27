---
type: Metric
title: Mean move of listed stocks
description: ''
okf_x_kind: simple
okf_x_model: fct_market_movers_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:mean_listed_percent_change
---

# Definition

* **Kind:** `simple`
* **Expression:** `avg(percent_change)`
* **Built on:** [fct_market_movers_daily](/tables/fct_market_movers_daily.md)
* **Dimensions:** `in_research_universe`, `list_name`, `tool`
