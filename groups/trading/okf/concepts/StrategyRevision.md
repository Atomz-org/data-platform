---
type: Concept
title: StrategyRevision
description: 'One revision of a strategy as the research loop judged it: development,
  selection-bias and hold-out statistics, and its outcome (validated, retired or in
  progress). A new idea is a new revision; a revision sees its hold-out once.'
okf_x_tier: group
okf_x_parent: null
okf_x_abstract: false
okf_x_identity: strategy_revision_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `deflated_sharpe` | decimal | [probability](/roles/probability.md) |
| `holdout_sharpe` | decimal | [ratio_statistic](/roles/ratio_statistic.md) |
| `outcome` | string | [status_enum](/roles/status_enum.md) |
| `pbo` | decimal | [probability](/roles/probability.md) |
| `revision` | integer | [ordinal](/roles/ordinal.md) |
| `strategy_id` | string | [foreign_key](/roles/foreign_key.md) |
| `strategy_revision_id` | string | [natural_key](/roles/natural_key.md) |

# Relations

* [backtest_trial_of_strategy_revision](/relations/backtest_trial_of_strategy_revision.md) — BacktestTrial tests StrategyRevision
* [strategy_revision_of_strategy](/relations/strategy_revision_of_strategy.md) — StrategyRevision is a revision of Strategy
