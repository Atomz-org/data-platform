# ADR-0001: dlt lands raw only; dbt owns staging, adjustment and grain

**Status:** accepted · 2026-12

## Context
data-platform's contract (and this repo's, so it can be exported unchanged): a source
lands what the provider sent, annotated with an ontology concept and roles, and every
derivation is in dbt where it is tested, documented and lineage-tracked.

## Decision
`market_data`, `strategy_library` and `research_ledger` resources only rename to the
annotation's names and add identity keys (`bar_id`). Returns, adjustment, features and
grain live in dbt (`int_bars__adjusted_returns`, `int_features__technical`,
`fct_feature_store_daily`). The research ledger is landed as written by the loop.

## Consequences
The knowledge graph sees every derivation as a dbt edge. A provider change shows up in
staging tests, not in silently different features.
