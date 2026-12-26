---
type: Concept
title: MarketIndex
description: A published index level series (NIFTY 50, NIFTY BANK, India VIX) used
  as benchmark or market state.
okf_x_tier: group
okf_x_parent: Product
okf_x_abstract: false
okf_x_identity: index_code
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `index_code` | string | [natural_key](/roles/natural_key.md) |
| `is_volatility_index` | boolean | [flag](/roles/flag.md) |

# Relations

* [index_level_of_market_index](/relations/index_level_of_market_index.md) — IndexLevel levels MarketIndex
* [market_regime_of_market_index](/relations/market_regime_of_market_index.md) — MarketRegime classifies MarketIndex
* [market_state_of_market_index](/relations/market_state_of_market_index.md) — MarketState reads MarketIndex
* [order_contains_product](/relations/order_contains_product.md) — Order contains Product
* [subscription_for_product](/relations/subscription_for_product.md) — Subscription for product Product
