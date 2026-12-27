---
type: Concept
title: BacktestTrial
description: One validation-stage run (R, B, V1-V6) of one strategy revision on one
  data window, as written to the hash-chained research ledger. Every trial counts
  toward the deflated-Sharpe trial total; none is ever deleted.
okf_x_defined_in: group
okf_x_parent: Event
okf_x_identity: trial_id
okf_x_kg_node: concept:BacktestTrial
okf_x_group_concept: ../../../../okf/concepts/BacktestTrial.md
---

Declared by this family: [BacktestTrial](../../../../okf/concepts/BacktestTrial.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [fct_backtest_trials](/tables/fct_backtest_trials.md)
* [fct_strategy_leaderboard](/tables/fct_strategy_leaderboard.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `deflated_sharpe` | decimal | probability |
| `max_drawdown` | decimal | rate_fraction |
| `pbo` | decimal | probability |
| `record_hash` | string | free_text |
| `sharpe` | decimal | ratio_statistic |
| `stage` | string | status_enum |
| `started_at` | timestamp | event_time |
| `strategy_id` | string | foreign_key |
| `trial_id` | string | natural_key |
| `verdict` | string | status_enum |
| `window_name` | string | status_enum |

# Relations

* BacktestTrial runs at ValidationStage — Every trial runs one stage of the pipeline.
* BacktestTrial tests Strategy — Every trial is one stage of one strategy revision.
* BacktestTrial tests StrategyRevision — Every ledger trial belongs to one revision; the revision's outcome is read from its trials.

# Raw tables that instantiate it

* `research_ledger.backtest_trials`

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
