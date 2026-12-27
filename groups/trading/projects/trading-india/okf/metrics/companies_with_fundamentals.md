---
type: Metric
title: Companies with fundamentals
description: ''
okf_x_kind: simple
okf_x_model: fct_stock_fundamentals_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:companies_with_fundamentals
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(distinct tradingsymbol)`
* **Built on:** [fct_stock_fundamentals_daily](/tables/fct_stock_fundamentals_daily.md)
* **Dimensions:** `desk_sector`, `in_research_universe`, `industry`
