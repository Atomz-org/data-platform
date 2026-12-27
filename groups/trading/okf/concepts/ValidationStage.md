---
type: Concept
title: ValidationStage
description: One stage of the pre-registered validation pipeline (R, B, V1-V6) and
  how the strategy revisions that reached it fared. The pass bars are gate.yaml's,
  fixed before results.
okf_x_tier: group
okf_x_parent: null
okf_x_abstract: false
okf_x_identity: stage
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `failed` | integer | [quantity](/roles/quantity.md) |
| `passed` | integer | [quantity](/roles/quantity.md) |
| `revisions` | integer | [quantity](/roles/quantity.md) |
| `stage` | string | [natural_key](/roles/natural_key.md) |

# Relations

* [backtest_trial_at_validation_stage](/relations/backtest_trial_at_validation_stage.md) — BacktestTrial runs at ValidationStage
