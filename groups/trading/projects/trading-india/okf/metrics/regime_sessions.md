---
type: Metric
title: Regime sessions
description: Group by regime_label for the share of sessions in each regime.
okf_x_kind: simple
okf_x_model: fct_market_regimes_daily
okf_x_time_column: regime_date
okf_x_kg_node: metric:regime_sessions
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(regime_id)`
* **Built on:** [fct_market_regimes_daily](/tables/fct_market_regimes_daily.md)
* **Dimensions:** `index_code`, `regime_label`, `rule_based_state`
