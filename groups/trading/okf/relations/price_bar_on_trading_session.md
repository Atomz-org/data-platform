---
type: Relation
title: price_bar_on_trading_session
description: Every daily bar falls on one observed session.
okf_x_tier: group
okf_x_domain: PriceBar
okf_x_range: TradingSession
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: trades
---

# Reading it

* PriceBar trades in TradingSession
* Reverse: TradingSession trades PriceBar

# Between

* Domain: [PriceBar](/concepts/PriceBar.md)
* Range: [TradingSession](/concepts/TradingSession.md)
