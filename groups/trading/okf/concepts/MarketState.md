---
type: Concept
title: MarketState
description: A rule-based reading of the benchmark on one session (trailing-year volatility
  percentile and 200-session trend). The transparent baseline a learned MarketRegime
  has to beat.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: market_state_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `index_code` | string | [foreign_key](/roles/foreign_key.md) |
| `market_state_id` | string | [natural_key](/roles/natural_key.md) |
| `trade_date` | date | [event_time](/roles/event_time.md) |
| `trend_state` | string | [status_enum](/roles/status_enum.md) |
| `vol_percentile_1y` | decimal | [rate_fraction](/roles/rate_fraction.md) |
| `volatility_state` | string | [status_enum](/roles/status_enum.md) |

# Relations

* [market_regime_beside_market_state](/relations/market_regime_beside_market_state.md) — MarketRegime is compared with MarketState
* [market_state_from_index_level](/relations/market_state_from_index_level.md) — MarketState is computed from IndexLevel
* [market_state_of_market_index](/relations/market_state_of_market_index.md) — MarketState reads MarketIndex
