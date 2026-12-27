---
type: Concept
title: Instrument
description: One listed equity, identified by its exchange symbol, quoted in INR.
okf_x_defined_in: group
okf_x_parent: Product
okf_x_identity: instrument_id
okf_x_kg_node: concept:Instrument
okf_x_group_concept: ../../../../okf/concepts/Instrument.md
---

Declared by this family: [Instrument](../../../../okf/concepts/Instrument.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [dim_instruments](/tables/dim_instruments.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `currency_code` | string | currency_code |
| `exchange_code` | string | foreign_key |
| `instrument_id` | string | natural_key |
| `instrument_name` | string | free_text |
| `sector` | string | status_enum |

# Relations

* BrokerOrder is an order for Instrument — Optional, as for Holding - only orders inside the desk's universe resolve to an Instrument.
* CompanyFundamentals values Instrument — Optional, as for FundamentalMetric.
* FundamentalMetric reports on Instrument — Optional — only companies in the desk's universe resolve to an Instrument; the rest keep their trading symbol.
* GttTrigger is a GTT for Instrument — Optional, as for Holding.
* Holding is a holding of Instrument — Optional — only holdings inside the desk's universe resolve to an Instrument; the rest keep their trading symbol.
* Instrument is listed on Exchange — Every instrument has one primary listing.
* MarketFeature describes Instrument — A feature row is one instrument's state after one session close.
* MarketMover ranks Instrument — Optional — list rows resolve by ticker; rows without a recognisable ticker keep the company name only.
* ModelForecast forecasts Instrument — A forecast is one model's probability for one instrument and session.
* NewsItem is about Instrument — Optional, as for FundamentalMetric.
* Order contains Product — Needs a line-item bridge in any physical model.
* Position is a position in Instrument — Optional, as for Holding — only positions inside the desk's universe resolve to an Instrument.
* PriceBar prices Instrument — Every session bar belongs to exactly one instrument.
* Signal targets Instrument — A signal is one instrument's target weight.
* Subscription for product Product — 
* Trade is a fill of Instrument — Optional, as for Holding.

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
