---
type: Metric
title: Share of up sessions
description: ''
okf_x_kind: ratio
okf_x_model: fct_daily_bars
okf_x_time_column: trade_date
okf_x_kg_node: metric:up_session_ratio
---

# Definition

* **Kind:** `ratio`
* **Expression:** derived
* **Ratio:** `up_sessions` / `sessions` — re-divide at the reading grain, never average the ratio
* **Built on:** [fct_daily_bars](/tables/fct_daily_bars.md)
* **Dimensions:** `data_mode`
* **Built from:** [sessions](/metrics/sessions.md), [up_sessions](/metrics/up_sessions.md)
