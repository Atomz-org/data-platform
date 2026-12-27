---
type: Concept
title: MarketRegime
description: The benchmark's causal regime (calm / normal / stressed) and GARCH(1,1)
  volatility forecast for one session.
okf_x_defined_in: group
okf_x_parent: Event
okf_x_identity: regime_id
okf_x_kg_node: concept:MarketRegime
okf_x_group_concept: ../../../../okf/concepts/MarketRegime.md
---

Declared by this family: [MarketRegime](../../../../okf/concepts/MarketRegime.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [fct_market_regimes_daily](/tables/fct_market_regimes_daily.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `garch_vol_forecast` | decimal | ratio_statistic |
| `index_code` | string | foreign_key |
| `regime_date` | date | event_time |
| `regime_id` | string | natural_key |
| `regime_label` | string | status_enum |
| `stress_probability` | decimal | probability |

# Relations

* MarketRegime is compared with MarketState — The learned regime and the rule-based state of the same session, side by side.
* MarketRegime classifies MarketIndex — Regimes are fitted on the benchmark index only.

# Raw tables that instantiate it

* `research_ledger.market_regimes`

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
