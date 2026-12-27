---
type: Metric
title: Net funds (INR)
description: ''
okf_x_kind: simple
okf_x_model: fct_account_funds_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:account_net_funds
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(net)`
* **Built on:** [fct_account_funds_daily](/tables/fct_account_funds_daily.md)
* **Dimensions:** `segment`
