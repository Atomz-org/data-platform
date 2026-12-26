# trading — group context

@kg/group_card.md

Projects under `projects/` share this ontology (`ontology/`, browsable in `okf/`)
and these rules. A project is one market: one calendar, currency, cost schedule
and warehouse. A new market (`trading-us`) is a sister with its own seeds and
`config/costs_*.yaml`, never a column.

## Business rules the graph cannot encode
- Prices (`unit_price`), returns (`return_fraction`) and Sharpes
  (`ratio_statistic`) are not additive: average them, never sum across instruments.
- Every reported number is net of `config/costs_nse_equity.yaml`.
- No look-ahead: a feature at t uses data to the close of t; a weight decided at
  close t trades at the next open.
- NSE cash equity is long-only. A short leg sets `requires_fno=True`, is costed
  as stock futures and stays research-only.
- The ledger (`research/<mode>/ledger.jsonl`) is append-only and the hold-out
  (`holdout.yaml`) is sealed once: no person or agent edits either.
- Pass bars live in the root `gate.yaml` `research:`, fixed before results. A
  change needs an ADR and applies to the next revision only.
- dlt lands raw; dbt owns staging, adjustment and grain. No transform in dlt, no
  join in staging.

## Cross-entity work
Only a `trading-rollup` project may read sister warehouses, via ATTACH READ_ONLY.
