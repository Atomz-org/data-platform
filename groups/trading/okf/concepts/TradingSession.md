---
type: Concept
title: TradingSession
description: One NSE session as observed, a day the benchmark printed. Holidays are
  absent sessions, never a hard-coded list.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: trade_date
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `days_since_prior_session` | integer | [quantity](/roles/quantity.md) |
| `is_month_end_session` | boolean | [flag](/roles/flag.md) |
| `is_week_end_session` | boolean | [flag](/roles/flag.md) |
| `session_index` | integer | [ordinal](/roles/ordinal.md) |
| `trade_date` | date | [event_time](/roles/event_time.md) |

# Relations

* [index_level_on_trading_session](/relations/index_level_on_trading_session.md) — IndexLevel is printed in TradingSession
* [price_bar_on_trading_session](/relations/price_bar_on_trading_session.md) — PriceBar trades in TradingSession
