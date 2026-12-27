---
type: Metric
title: Open positions
description: ''
okf_x_kind: simple
okf_x_model: fct_portfolio_positions_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:open_positions
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(position_id)`
* **Built on:** [fct_portfolio_positions_daily](/tables/fct_portfolio_positions_daily.md)
* **Dimensions:** `in_research_universe`, `product`
