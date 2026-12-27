---
type: Metric
title: Mutual fund holdings
description: ''
okf_x_kind: simple
okf_x_model: fct_mf_holdings_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:mf_holdings_count
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(holding_id)`
* **Built on:** [fct_mf_holdings_daily](/tables/fct_mf_holdings_daily.md)
* **Dimensions:** `fund`
