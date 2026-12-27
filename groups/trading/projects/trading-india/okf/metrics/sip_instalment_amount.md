---
type: Metric
title: Active SIP instalments (INR)
description: Latest snapshot in the window; group by frequency.
okf_x_kind: simple
okf_x_model: fct_mf_sips_daily
okf_x_time_column: snapshot_date
okf_x_kg_node: metric:sip_instalment_amount
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(case when is_active then instalment_amount else 0 end)`
* **Built on:** [fct_mf_sips_daily](/tables/fct_mf_sips_daily.md)
* **Dimensions:** `frequency`, `fund`, `status`
