---
type: Metric
title: Holdings
description: ''
okf_x_kind: simple
okf_x_model: fct_portfolio_holdings_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:holdings_count
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(holding_id)`
* **Built on:** [fct_portfolio_holdings_daily](/tables/fct_portfolio_holdings_daily.md)
* **Dimensions:** `exchange_code`, `in_research_universe`, `sector`
