---
type: Metric
title: Portfolio cost (INR)
description: ''
okf_x_kind: simple
okf_x_model: fct_portfolio_holdings_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:portfolio_cost_value
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(cost_value)`
* **Built on:** [fct_portfolio_holdings_daily](/tables/fct_portfolio_holdings_daily.md)
* **Dimensions:** `exchange_code`, `in_research_universe`, `sector`
* **Derived from it:** [portfolio_return_on_cost](/metrics/portfolio_return_on_cost.md)
