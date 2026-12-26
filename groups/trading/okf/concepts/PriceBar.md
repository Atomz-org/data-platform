---
type: Concept
title: PriceBar
description: One instrument's open/high/low/close/volume for one exchange session.
  Prices are never summed.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: bar_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `adj_close` | decimal | [unit_price](/roles/unit_price.md) |
| `bar_id` | string | [natural_key](/roles/natural_key.md) |
| `close` | decimal | [unit_price](/roles/unit_price.md) |
| `currency` | string | [currency_code](/roles/currency_code.md) |
| `instrument_id` | string | [foreign_key](/roles/foreign_key.md) |
| `trade_date` | date | [event_time](/roles/event_time.md) |
| `volume` | integer | [quantity](/roles/quantity.md) |

# Relations

* [market_feature_from_price_bar](/relations/market_feature_from_price_bar.md) — MarketFeature is computed from PriceBar
* [price_bar_of_instrument](/relations/price_bar_of_instrument.md) — PriceBar prices Instrument
* [price_bar_on_exchange](/relations/price_bar_on_exchange.md) — PriceBar is quoted on Exchange
* [price_bar_on_trading_session](/relations/price_bar_on_trading_session.md) — PriceBar trades in TradingSession
