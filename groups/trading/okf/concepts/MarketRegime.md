---
type: Concept
title: MarketRegime
description: The benchmark's causal regime (calm / normal / stressed) and GARCH(1,1)
  volatility forecast for one session.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: regime_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `garch_vol_forecast` | decimal | [ratio_statistic](/roles/ratio_statistic.md) |
| `index_code` | string | [foreign_key](/roles/foreign_key.md) |
| `regime_date` | date | [event_time](/roles/event_time.md) |
| `regime_id` | string | [natural_key](/roles/natural_key.md) |
| `regime_label` | string | [status_enum](/roles/status_enum.md) |
| `stress_probability` | decimal | [probability](/roles/probability.md) |

# Relations

* [market_regime_beside_market_state](/relations/market_regime_beside_market_state.md) — MarketRegime is compared with MarketState
* [market_regime_of_market_index](/relations/market_regime_of_market_index.md) — MarketRegime classifies MarketIndex
