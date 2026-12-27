---
type: Concept
title: Instrument
description: One listed equity, identified by its exchange symbol, quoted in INR.
okf_x_tier: group
okf_x_parent: Product
okf_x_abstract: false
okf_x_identity: instrument_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `currency_code` | string | [currency_code](/roles/currency_code.md) |
| `exchange_code` | string | [foreign_key](/roles/foreign_key.md) |
| `instrument_id` | string | [natural_key](/roles/natural_key.md) |
| `instrument_name` | string | [free_text](/roles/free_text.md) |
| `sector` | string | [status_enum](/roles/status_enum.md) |

# Relations

* [broker_order_of_instrument](/relations/broker_order_of_instrument.md) — BrokerOrder is an order for Instrument
* [company_fundamentals_of_instrument](/relations/company_fundamentals_of_instrument.md) — CompanyFundamentals values Instrument
* [fundamental_metric_of_instrument](/relations/fundamental_metric_of_instrument.md) — FundamentalMetric reports on Instrument
* [gtt_trigger_of_instrument](/relations/gtt_trigger_of_instrument.md) — GttTrigger is a GTT for Instrument
* [holding_of_instrument](/relations/holding_of_instrument.md) — Holding is a holding of Instrument
* [instrument_listed_on_exchange](/relations/instrument_listed_on_exchange.md) — Instrument is listed on Exchange
* [market_feature_of_instrument](/relations/market_feature_of_instrument.md) — MarketFeature describes Instrument
* [market_mover_of_instrument](/relations/market_mover_of_instrument.md) — MarketMover ranks Instrument
* [model_forecast_for_instrument](/relations/model_forecast_for_instrument.md) — ModelForecast forecasts Instrument
* [news_item_about_instrument](/relations/news_item_about_instrument.md) — NewsItem is about Instrument
* [order_contains_product](/relations/order_contains_product.md) — Order contains Product
* [position_of_instrument](/relations/position_of_instrument.md) — Position is a position in Instrument
* [price_bar_of_instrument](/relations/price_bar_of_instrument.md) — PriceBar prices Instrument
* [signal_for_instrument](/relations/signal_for_instrument.md) — Signal targets Instrument
* [subscription_for_product](/relations/subscription_for_product.md) — Subscription for product Product
* [trade_of_instrument](/relations/trade_of_instrument.md) — Trade is a fill of Instrument
