---
type: Metric
title: Traded value (INR)
description: Quantity times price over fills; group by transaction_type for buys and
  sells.
okf_x_kind: simple
okf_x_model: fct_broker_trades
okf_x_time_column: trade_date
okf_x_kg_node: metric:traded_value
---

# Definition

* **Kind:** `simple`
* **Expression:** `sum(trade_value)`
* **Built on:** [fct_broker_trades](/tables/fct_broker_trades.md)
* **Dimensions:** `product`, `tradingsymbol`, `transaction_type`
