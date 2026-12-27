---
type: Metric
title: Positions P&L (INR)
description: ''
okf_x_kind: simple
okf_x_model: fct_portfolio_positions_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:positions_pnl
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(pnl)`
* **Built on:** [fct_portfolio_positions_daily](/tables/fct_portfolio_positions_daily.md)
* **Dimensions:** `in_research_universe`, `product`
