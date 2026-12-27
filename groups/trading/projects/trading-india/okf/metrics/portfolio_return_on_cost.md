---
type: Metric
title: Return on cost
description: Unrealised P&L over cost, at the latest snapshot in the window.
okf_x_kind: ratio
okf_x_model: fct_portfolio_holdings_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:portfolio_return_on_cost
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `portfolio_unrealised_pnl` / `portfolio_cost_value` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_portfolio_holdings_daily](/tables/fct_portfolio_holdings_daily.md)
* **Dimensions:** `exchange_code`, `in_research_universe`, `sector`
* **Built from:** [portfolio_cost_value](/metrics/portfolio_cost_value.md), [portfolio_unrealised_pnl](/metrics/portfolio_unrealised_pnl.md)
