---
type: Metric
title: Median P/E
description: Median trailing P/E of the companies with fundamentals; group by desk_sector.
okf_x_kind: simple
okf_x_model: fct_stock_fundamentals_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:median_pe_ratio
---

# Definition

* **Kind:** `simple`
* **Expression:** `percentile_cont(0.5) within group (order by pe_ratio)`
* **Built on:** [fct_stock_fundamentals_daily](/tables/fct_stock_fundamentals_daily.md)
* **Dimensions:** `desk_sector`, `in_research_universe`, `industry`
