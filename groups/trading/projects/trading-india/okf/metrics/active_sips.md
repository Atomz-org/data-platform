---
type: Metric
title: Active SIPs
description: ''
okf_x_kind: simple
okf_x_model: fct_mf_sips_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:active_sips
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(case when is_active then 1 else 0 end)`
* **Built on:** [fct_mf_sips_daily](/tables/fct_mf_sips_daily.md)
* **Dimensions:** `frequency`, `fund`, `status`
