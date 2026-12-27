---
type: Concept
title: BacktestTrial
description: One validation-stage run (R, B, V1-V6) of one strategy revision on one
  data window, as written to the hash-chained research ledger. Every trial counts
  toward the deflated-Sharpe trial total; none is ever deleted.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: trial_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `deflated_sharpe` | decimal | [probability](/roles/probability.md) |
| `max_drawdown` | decimal | [rate_fraction](/roles/rate_fraction.md) |
| `pbo` | decimal | [probability](/roles/probability.md) |
| `record_hash` | string | [free_text](/roles/free_text.md) |
| `sharpe` | decimal | [ratio_statistic](/roles/ratio_statistic.md) |
| `stage` | string | [status_enum](/roles/status_enum.md) |
| `started_at` | timestamp | [event_time](/roles/event_time.md) |
| `strategy_id` | string | [foreign_key](/roles/foreign_key.md) |
| `trial_id` | string | [natural_key](/roles/natural_key.md) |
| `verdict` | string | [status_enum](/roles/status_enum.md) |
| `window_name` | string | [status_enum](/roles/status_enum.md) |

# Relations

* [backtest_trial_at_validation_stage](/relations/backtest_trial_at_validation_stage.md) — BacktestTrial runs at ValidationStage
* [backtest_trial_of_strategy](/relations/backtest_trial_of_strategy.md) — BacktestTrial tests Strategy
* [backtest_trial_of_strategy_revision](/relations/backtest_trial_of_strategy_revision.md) — BacktestTrial tests StrategyRevision
