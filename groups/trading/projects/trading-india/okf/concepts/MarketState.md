---
type: Concept
title: MarketState
description: A rule-based reading of the benchmark on one session (trailing-year volatility
  percentile and 200-session trend). The transparent baseline a learned MarketRegime
  has to beat.
okf_x_defined_in: group
okf_x_parent: Event
okf_x_identity: market_state_id
okf_x_kg_node: concept:MarketState
okf_x_group_concept: ../../../../okf/concepts/MarketState.md
---

Declared by this family: [MarketState](../../../../okf/concepts/MarketState.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [fct_market_state_daily](/tables/fct_market_state_daily.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `index_code` | string | foreign_key |
| `market_state_id` | string | natural_key |
| `trade_date` | date | event_time |
| `trend_state` | string | status_enum |
| `vol_percentile_1y` | decimal | rate_fraction |
| `volatility_state` | string | status_enum |

# Relations

* MarketRegime is compared with MarketState — The learned regime and the rule-based state of the same session, side by side.
* MarketState is computed from IndexLevel — One state per benchmark level, from data up to that session's close.
* MarketState reads MarketIndex — The state is read from the benchmark index only.

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
* **Decision** ADR-0013 — a concept on every node, from dlt extraction to the answers (accepted · 2026-12)
