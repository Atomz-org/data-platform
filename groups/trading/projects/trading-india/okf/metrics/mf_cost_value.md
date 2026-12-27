---
type: Metric
title: Mutual fund cost (INR)
description: ''
okf_x_kind: simple
okf_x_model: fct_mf_holdings_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:mf_cost_value
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(cost_value)`
* **Built on:** [fct_mf_holdings_daily](/tables/fct_mf_holdings_daily.md)
* **Dimensions:** `fund`
