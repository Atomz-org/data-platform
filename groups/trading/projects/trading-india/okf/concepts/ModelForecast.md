---
type: Concept
title: ModelForecast
description: One model's walk-forward, purged, out-of-sample probability that a long
  entered on that session closes in profit under the triple barrier (the meta-label).
okf_x_defined_in: group
okf_x_parent: Event
okf_x_identity: forecast_id
okf_x_kg_node: concept:ModelForecast
okf_x_group_concept: ../../../../okf/concepts/ModelForecast.md
---

Declared by this family: [ModelForecast](../../../../okf/concepts/ModelForecast.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [fct_model_forecasts_daily](/tables/fct_model_forecasts_daily.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `forecast_date` | date | event_time |
| `forecast_id` | string | natural_key |
| `instrument_id` | string | foreign_key |
| `model_id` | string | status_enum |
| `prob_up` | decimal | probability |

# Relations

* ModelForecast forecasts Instrument — A forecast is one model's probability for one instrument and session.

# Raw tables that instantiate it

* `research_ledger.model_forecasts`

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
