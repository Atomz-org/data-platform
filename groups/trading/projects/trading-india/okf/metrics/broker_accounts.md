---
type: Metric
title: Kite accounts
description: ''
okf_x_kind: simple
okf_x_model: dim_broker_accounts
okf_x_time_column: as_of_date
okf_x_kg_node: metric:broker_accounts
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(distinct account_ref)`
* **Built on:** [dim_broker_accounts](/tables/dim_broker_accounts.md)
* **Dimensions:** `broker`, `has_fno_product`
