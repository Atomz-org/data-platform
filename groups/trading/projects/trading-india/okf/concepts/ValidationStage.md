---
type: Concept
title: ValidationStage
description: One stage of the pre-registered validation pipeline (R, B, V1-V6) and
  how the strategy revisions that reached it fared. The pass bars are gate.yaml's,
  fixed before results.
okf_x_defined_in: group
okf_x_parent: null
okf_x_identity: stage
okf_x_kg_node: concept:ValidationStage
okf_x_group_concept: ../../../../okf/concepts/ValidationStage.md
---

Declared by this family: [ValidationStage](../../../../okf/concepts/ValidationStage.md) in `groups/trading/ontology/extension.yaml`, shared by every sister of `trading`.

# Instantiated by

* [rpt_research_funnel](/tables/rpt_research_funnel.md)

# Properties

| Property | Datatype | Role |
|---|---|---|
| `failed` | integer | quantity |
| `passed` | integer | quantity |
| `revisions` | integer | quantity |
| `stage` | string | natural_key |

# Relations

* BacktestTrial runs at ValidationStage — Every trial runs one stage of the pipeline.

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
* **Decision** ADR-0013 — a concept on every node, from dlt extraction to the answers (accepted · 2026-12)
