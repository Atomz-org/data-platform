---
type: Concept
title: Strategy
description: 'An implemented, versioned trading rule: a hypothesis, its parameters
  and grid, the features it reads and whether it needs F&O. A new idea is a new revision.'
okf_x_tier: group
okf_x_parent: Product
okf_x_abstract: false
okf_x_identity: strategy_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `card_id` | string | [foreign_key](/roles/foreign_key.md) |
| `family` | string | [status_enum](/roles/status_enum.md) |
| `requires_fno` | boolean | [flag](/roles/flag.md) |
| `revision` | integer | [quantity](/roles/quantity.md) |
| `strategy_id` | string | [natural_key](/roles/natural_key.md) |

# Relations

* [backtest_trial_of_strategy](/relations/backtest_trial_of_strategy.md) — BacktestTrial tests Strategy
* [order_contains_product](/relations/order_contains_product.md) — Order contains Product
* [signal_of_strategy](/relations/signal_of_strategy.md) — Signal is emitted by Strategy
* [strategy_implements_card](/relations/strategy_implements_card.md) — Strategy implements StrategyCard
* [strategy_revision_of_strategy](/relations/strategy_revision_of_strategy.md) — StrategyRevision is a revision of Strategy
* [subscription_for_product](/relations/subscription_for_product.md) — Subscription for product Product
