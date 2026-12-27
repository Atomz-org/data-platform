---
type: Concept
title: StrategyCard
description: A published strategy idea with its rationale, rules, data needs, failure
  modes and original research — the vendored awesome-claude-trading library. A card
  is a lead, never a result.
okf_x_tier: group
okf_x_parent: null
okf_x_abstract: false
okf_x_identity: card_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `asset_class` | string | [status_enum](/roles/status_enum.md) |
| `card_id` | string | [natural_key](/roles/natural_key.md) |
| `level` | string | [status_enum](/roles/status_enum.md) |
| `reference` | string | [free_text](/roles/free_text.md) |
| `source_commit` | string | [free_text](/roles/free_text.md) |

# Relations

* [strategy_implements_card](/relations/strategy_implements_card.md) — Strategy implements StrategyCard
