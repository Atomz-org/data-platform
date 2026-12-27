---
type: Concept
title: PriceBar
description: One instrument's open/high/low/close/volume for one exchange session.
  Prices are never summed.
okf_x_defined_in: group
okf_x_parent: Event
okf_x_identity: bar_id
okf_x_kg_node: concept:PriceBar
okf_x_group_concept: ../../../../okf/concepts/PriceBar.md
---

Declared by this family: [PriceBar](../../../../okf/concepts/PriceBar.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [fct_broker_orders](/tables/fct_broker_orders.md)
* [fct_broker_prices_daily](/tables/fct_broker_prices_daily.md)
* [fct_broker_trades](/tables/fct_broker_trades.md)
* [fct_daily_bars](/tables/fct_daily_bars.md)
* [fct_feature_store_daily](/tables/fct_feature_store_daily.md)
* [fct_gtt_triggers_daily](/tables/fct_gtt_triggers_daily.md)
* [fct_market_movers_daily](/tables/fct_market_movers_daily.md)
* [fct_portfolio_holdings_daily](/tables/fct_portfolio_holdings_daily.md)
* [fct_stock_fundamentals_daily](/tables/fct_stock_fundamentals_daily.md)
* [fct_stock_news](/tables/fct_stock_news.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `adj_close` | decimal | unit_price |
| `bar_id` | string | natural_key |
| `close` | decimal | unit_price |
| `currency` | string | currency_code |
| `instrument_id` | string | foreign_key |
| `trade_date` | date | event_time |
| `volume` | integer | quantity |

# Relations

* MarketFeature is computed from PriceBar — One feature row per daily bar, from bars up to that session's close.
* PriceBar prices Instrument — Every session bar belongs to exactly one instrument.
* PriceBar is quoted on Exchange — The venue whose official close the bar carries.
* PriceBar trades in TradingSession — Every daily bar falls on one observed session.

# Raw tables that instantiate it

* `market_data.daily_bars`
* `kite.kite_candles`

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
