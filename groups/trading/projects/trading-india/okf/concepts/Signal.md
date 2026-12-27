---
type: Concept
title: Signal
description: One validated strategy's target portfolio weight for one instrument after
  one session close.
okf_x_defined_in: group
okf_x_parent: Event
okf_x_identity: signal_id
okf_x_kg_node: concept:Signal
okf_x_group_concept: ../../../../okf/concepts/Signal.md
---

Declared by this family: [Signal](../../../../okf/concepts/Signal.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [fct_strategy_signals_daily](/tables/fct_strategy_signals_daily.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `instrument_id` | string | foreign_key |
| `signal_date` | date | event_time |
| `signal_id` | string | natural_key |
| `strategy_id` | string | foreign_key |
| `target_weight` | decimal | weight |

# Relations

* Signal targets Instrument — A signal is one instrument's target weight.
* Signal is emitted by Strategy — Only validated strategies emit signals.

# Raw tables that instantiate it

* `research_ledger.signals`

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
