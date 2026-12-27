---
type: Metric
title: Portfolio market value (INR)
description: Latest snapshot in the window; group by sector for exposure.
okf_x_kind: simple
okf_x_model: fct_portfolio_holdings_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:portfolio_market_value
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(market_value)`
* **Built on:** [fct_portfolio_holdings_daily](/tables/fct_portfolio_holdings_daily.md)
* **Dimensions:** `exchange_code`, `in_research_universe`, `sector`
