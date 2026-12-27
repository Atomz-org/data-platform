---
type: Metric
title: GTTs
description: Latest snapshot in the window; group by status.
okf_x_kind: simple
okf_x_model: fct_gtt_triggers_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:gtt_count
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(gtt_key)`
* **Built on:** [fct_gtt_triggers_daily](/tables/fct_gtt_triggers_daily.md)
* **Dimensions:** `leg_transaction_type`, `status`, `trigger_type`
