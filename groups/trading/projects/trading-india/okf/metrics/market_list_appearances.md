---
type: Metric
title: Market list appearances
description: Rows on IndianAPI's market lists at the latest snapshot; group by list_name
  or tool.
okf_x_kind: simple
okf_x_model: fct_market_movers_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:market_list_appearances
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(mover_id)`
* **Built on:** [fct_market_movers_daily](/tables/fct_market_movers_daily.md)
* **Dimensions:** `in_research_universe`, `list_name`, `tool`
