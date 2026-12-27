---
type: Relation
title: model_forecast_for_instrument
description: A forecast is one model's probability for one instrument and session.
okf_x_tier: group
okf_x_domain: ModelForecast
okf_x_range: Instrument
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is forecast by
---

# Reading it

* ModelForecast forecasts Instrument
* Reverse: Instrument is forecast by ModelForecast

# Between

* Domain: [ModelForecast](/concepts/ModelForecast.md)
* Range: [Instrument](/concepts/Instrument.md)
