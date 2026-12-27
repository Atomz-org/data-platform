# ADR-0013: a concept on every node, from dlt extraction to the answers

**Status:** accepted · 2026-12

## Context
The ontology starts at each dlt resource: `@annotate` names its concept and the roles of its
columns. Below staging it stopped. All four intermediate models, four marts and all five
seeds carried no class, so the knowledge graph could not say what
`fct_strategy_leaderboard` or `dim_trading_calendar` is, and nothing noticed. The
maintainer asked for the ontology to run from extraction to the very end.

## Decision
- Every dbt model and seed names a class in `meta.ontology_class`. A node that describes
  no entity says why in `meta.ontology_exempt`: the MetricFlow time spine and the two
  mapping seeds.
- What dbt derives and no dlt resource lands gets its own class, joined by relations to
  the classes it is read from:
  - `TradingSession`, for `dim_trading_calendar`;
  - `MarketState`, for `fct_market_state_daily`;
  - `StrategyRevision`, for `fct_strategy_leaderboard`;
  - `ValidationStage`, for `rpt_research_funnel`.
- A class identity is one property, so `fct_strategy_leaderboard` gains
  `strategy_revision_id` (`strategy@revision`) as its row key, tested unique and not null.
- A model's class may differ from its parents' only along a relation of the topology.
  `tst ontology validate` checks the whole chain over each project's knowledge graph:
  extracted, carried, rooted, continuous and delivered (`tst.kg.lineage`).

## Consequences
- The leaderboard change is additive: one new column, and no existing column changes.
  It feeds the `strategy_leaderboard` exposure, which the quant agent and the
  research-cycle skill read by column name. data-platform's impact gate reports that
  radius as breaking and passes because this record is in the same change.
- A new model, seed or class change now needs a class or a stated reason, and a relation
  where the class changes. That is the cost, and it is the point.
- A mapping seed becomes an entity only if a question needs it as one; until then it
  stays exempt.
