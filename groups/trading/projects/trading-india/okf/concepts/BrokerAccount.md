---
type: Concept
title: BrokerAccount
description: One brokerage account's entitlements (exchanges, products, order types).
  Identified by a one-way reference, never by the client ID, name or email.
okf_x_defined_in: group
okf_x_parent: Agreement
okf_x_identity: account_ref
okf_x_kg_node: concept:BrokerAccount
okf_x_group_concept: ../../../../okf/concepts/BrokerAccount.md
---

Declared by this family: [BrokerAccount](../../../../okf/concepts/BrokerAccount.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [dim_broker_accounts](/tables/dim_broker_accounts.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `account_ref` | string | natural_key |
| `broker` | string | status_enum |
| `exchanges` | string | free_text |
| `products` | string | free_text |
| `user_type` | string | status_enum |

# Relations

* BrokerOrder is placed in BrokerAccount — Every order belongs to one account.
* FundsSnapshot funds BrokerAccount — One row per account segment per snapshot date.
* GttTrigger stands in BrokerAccount — Every GTT belongs to one account.
* Holding is held in BrokerAccount — Every holding snapshot belongs to one account.
* MutualFundOrder is placed in BrokerAccount — Every fund order belongs to one account.
* MutualFundSip runs in BrokerAccount — Every SIP belongs to one account.
* Position is open in BrokerAccount — Every position snapshot belongs to one account.
* Trade is filled in BrokerAccount — Every fill belongs to one account.

# Raw tables that instantiate it

* `kite.kite_profile`

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
