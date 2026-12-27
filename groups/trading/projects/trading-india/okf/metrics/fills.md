---
type: Metric
title: Fills
description: ''
okf_x_kind: simple
okf_x_model: fct_broker_trades
okf_x_time_column: trade_date
okf_x_kg_node: metric:fills
---

# Definition

* **Kind:** `simple`
* **Expression:** `count(trade_key)`
* **Built on:** [fct_broker_trades](/tables/fct_broker_trades.md)
* **Dimensions:** `product`, `tradingsymbol`, `transaction_type`
