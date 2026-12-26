---
type: Relation
title: index_level_on_trading_session
description: A session exists because the benchmark printed a level that day.
okf_x_tier: group
okf_x_domain: IndexLevel
okf_x_range: TradingSession
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: prints
---

# Reading it

* IndexLevel is printed in TradingSession
* Reverse: TradingSession prints IndexLevel

# Between

* Domain: [IndexLevel](/concepts/IndexLevel.md)
* Range: [TradingSession](/concepts/TradingSession.md)
