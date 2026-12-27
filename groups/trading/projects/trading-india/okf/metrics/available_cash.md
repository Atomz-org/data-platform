---
type: Metric
title: Available cash (INR)
description: Latest snapshot in the window; group by segment.
okf_x_kind: simple
okf_x_model: fct_account_funds_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:available_cash
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(available_cash)`
* **Built on:** [fct_account_funds_daily](/tables/fct_account_funds_daily.md)
* **Dimensions:** `segment`
