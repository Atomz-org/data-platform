---
type: Concept
title: Signal
description: One validated strategy's target portfolio weight for one instrument after
  one session close.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: signal_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `instrument_id` | string | [foreign_key](/roles/foreign_key.md) |
| `signal_date` | date | [event_time](/roles/event_time.md) |
| `signal_id` | string | [natural_key](/roles/natural_key.md) |
| `strategy_id` | string | [foreign_key](/roles/foreign_key.md) |
| `target_weight` | decimal | [weight](/roles/weight.md) |

# Relations

* [signal_for_instrument](/relations/signal_for_instrument.md) — Signal targets Instrument
* [signal_of_strategy](/relations/signal_of_strategy.md) — Signal is emitted by Strategy
