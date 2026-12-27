---
type: Metric
title: Sessions with a signal
description: ''
okf_x_kind: simple
okf_x_model: fct_strategy_signals_daily
okf_x_time_column: signal_date
okf_x_kg_node: metric:signal_sessions
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(distinct signal_date)`
* **Built on:** [fct_strategy_signals_daily](/tables/fct_strategy_signals_daily.md)
* **Dimensions:** `sector`
* **Derived from it:** [avg_gross_exposure](/metrics/avg_gross_exposure.md)
