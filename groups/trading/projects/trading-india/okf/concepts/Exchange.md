---
type: Concept
title: Exchange
description: A regulated venue that lists instruments and publishes the official session
  prices.
okf_x_defined_in: group
okf_x_parent: Organization
okf_x_identity: exchange_code
okf_x_kg_node: concept:Exchange
okf_x_group_concept: ../../../../okf/concepts/Exchange.md
---

Declared by this family: [Exchange](../../../../okf/concepts/Exchange.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [dim_exchanges](/tables/dim_exchanges.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `country_code` | string | geo_country |
| `exchange_code` | string | natural_key |
| `mic` | string | status_enum |
| `timezone` | string | status_enum |

# Relations

* BrokerOrder is sent to Exchange — The exchange (or segment, such as NFO) the order goes to.
* Contract signed by Organization — 
* Customer belongs to Organization — A customer may sit under a parent organization.
* GttTrigger is set on Exchange — The exchange the GTT's order would go to.
* Holding is quoted on Exchange — The exchange Kite values the holding on (NSE or BSE).
* Instrument is listed on Exchange — Every instrument has one primary listing.
* Position is open on Exchange — The exchange (or segment, such as NFO) the position is open on.
* PriceBar is quoted on Exchange — The venue whose official close the bar carries.
* Trade is filled on Exchange — The exchange the fill happened on.

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
