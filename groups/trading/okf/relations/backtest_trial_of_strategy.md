---
type: Relation
title: backtest_trial_of_strategy
description: Every trial is one stage of one strategy revision.
okf_x_tier: group
okf_x_domain: BacktestTrial
okf_x_range: Strategy
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is tested by
---

# Reading it

* BacktestTrial tests Strategy
* Reverse: Strategy is tested by BacktestTrial

# Between

* Domain: [BacktestTrial](/concepts/BacktestTrial.md)
* Range: [Strategy](/concepts/Strategy.md)
