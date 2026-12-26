---
type: Concept
title: IndexLevel
description: One index's level for one session.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: index_bar_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `close` | decimal | [unit_price](/roles/unit_price.md) |
| `index_bar_id` | string | [natural_key](/roles/natural_key.md) |
| `index_code` | string | [foreign_key](/roles/foreign_key.md) |
| `trade_date` | date | [event_time](/roles/event_time.md) |

# Relations

* [index_level_of_market_index](/relations/index_level_of_market_index.md) — IndexLevel levels MarketIndex
* [index_level_on_trading_session](/relations/index_level_on_trading_session.md) — IndexLevel is printed in TradingSession
* [market_state_from_index_level](/relations/market_state_from_index_level.md) — MarketState is computed from IndexLevel
