---
type: Concept
title: Exchange
description: A regulated venue that lists instruments and publishes the official session
  prices.
okf_x_tier: group
okf_x_parent: Organization
okf_x_abstract: false
okf_x_identity: exchange_code
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `country_code` | string | [geo_country](/roles/geo_country.md) |
| `exchange_code` | string | [natural_key](/roles/natural_key.md) |
| `mic` | string | [status_enum](/roles/status_enum.md) |
| `timezone` | string | [status_enum](/roles/status_enum.md) |

# Relations

* [broker_order_on_exchange](/relations/broker_order_on_exchange.md) — BrokerOrder is sent to Exchange
* [contract_signed_by_organization](/relations/contract_signed_by_organization.md) — Contract signed by Organization
* [customer_belongs_to_organization](/relations/customer_belongs_to_organization.md) — Customer belongs to Organization
* [gtt_trigger_on_exchange](/relations/gtt_trigger_on_exchange.md) — GttTrigger is set on Exchange
* [holding_on_exchange](/relations/holding_on_exchange.md) — Holding is quoted on Exchange
* [instrument_listed_on_exchange](/relations/instrument_listed_on_exchange.md) — Instrument is listed on Exchange
* [position_on_exchange](/relations/position_on_exchange.md) — Position is open on Exchange
* [price_bar_on_exchange](/relations/price_bar_on_exchange.md) — PriceBar is quoted on Exchange
* [trade_on_exchange](/relations/trade_on_exchange.md) — Trade is filled on Exchange
