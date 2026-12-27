---
type: Relation
title: backtest_trial_of_strategy_revision
description: Every ledger trial belongs to one revision; the revision's outcome is
  read from its trials.
okf_x_tier: group
okf_x_domain: BacktestTrial
okf_x_range: StrategyRevision
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is tested by
---

# Reading it

* BacktestTrial tests StrategyRevision
* Reverse: StrategyRevision is tested by BacktestTrial

# Between

* Domain: [BacktestTrial](/concepts/BacktestTrial.md)
* Range: [StrategyRevision](/concepts/StrategyRevision.md)
