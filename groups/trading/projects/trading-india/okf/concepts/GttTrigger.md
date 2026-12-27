---
type: Concept
title: GttTrigger
description: One good-till-triggered order standing in the account on one snapshot
  date - type, status, trigger prices and its first leg. Created by the account holder
  in Kite, never by the desk.
okf_x_defined_in: group
okf_x_parent: Order
okf_x_identity: gtt_key
okf_x_kg_node: concept:GttTrigger
okf_x_group_concept: ../../../../okf/concepts/GttTrigger.md
---

Declared by this family: [GttTrigger](../../../../okf/concepts/GttTrigger.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [fct_account_funds_daily](/tables/fct_account_funds_daily.md)
* [fct_mf_holdings_daily](/tables/fct_mf_holdings_daily.md)
* [fct_mf_orders](/tables/fct_mf_orders.md)
* [fct_mf_sips_daily](/tables/fct_mf_sips_daily.md)
* [fct_portfolio_positions_daily](/tables/fct_portfolio_positions_daily.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `account_ref` | string | foreign_key |
| `gtt_id` | string | natural_key |
| `gtt_key` | string | surrogate_key |
| `last_price` | decimal | unit_price |
| `snapshot_date` | date | event_time |
| `status` | string | status_enum |
| `tradingsymbol` | string | foreign_key |
| `trigger_type` | string | status_enum |

# Relations

* Customer places Order — 
* GttTrigger stands in BrokerAccount — Every GTT belongs to one account.
* GttTrigger is a GTT for Instrument — Optional, as for Holding.
* GttTrigger is set on Exchange — The exchange the GTT's order would go to.
* Order contains Product — Needs a line-item bridge in any physical model.
* Order settled by Payment — 

# Raw tables that instantiate it

* `kite.kite_gtt_triggers`

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
