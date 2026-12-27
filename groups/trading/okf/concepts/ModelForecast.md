---
type: Concept
title: ModelForecast
description: One model's walk-forward, purged, out-of-sample probability that a long
  entered on that session closes in profit under the triple barrier (the meta-label).
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: forecast_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `forecast_date` | date | [event_time](/roles/event_time.md) |
| `forecast_id` | string | [natural_key](/roles/natural_key.md) |
| `instrument_id` | string | [foreign_key](/roles/foreign_key.md) |
| `model_id` | string | [status_enum](/roles/status_enum.md) |
| `prob_up` | decimal | [probability](/roles/probability.md) |

# Relations

* [model_forecast_for_instrument](/relations/model_forecast_for_instrument.md) — ModelForecast forecasts Instrument
