---
type: Concept
title: MarketFeature
description: The causal feature vector of one instrument on one session (returns,
  volatility, momentum, oscillators, market-relative terms). Built in dbt from PriceBar
  and IndexLevel only; every value uses information up to the session close.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: feature_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `feature_id` | string | [natural_key](/roles/natural_key.md) |
| `instrument_id` | string | [foreign_key](/roles/foreign_key.md) |
| `mom_12_1` | decimal | [return_fraction](/roles/return_fraction.md) |
| `rsi_14` | decimal | [ratio_statistic](/roles/ratio_statistic.md) |
| `trade_date` | date | [event_time](/roles/event_time.md) |
| `vol_21` | decimal | [ratio_statistic](/roles/ratio_statistic.md) |

# Relations

* [market_feature_from_price_bar](/relations/market_feature_from_price_bar.md) — MarketFeature is computed from PriceBar
* [market_feature_of_instrument](/relations/market_feature_of_instrument.md) — MarketFeature describes Instrument
