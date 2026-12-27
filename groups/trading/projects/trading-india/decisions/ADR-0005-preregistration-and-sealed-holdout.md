# ADR-0005: Pre-registered criteria, a sealed hold-out, every trial counted

**Status:** accepted · 2026-12

## Context
With ten strategies, grids and repeated cycles, the best backtest is mostly luck unless
the desk counts how many it tried (Bailey & López de Prado 2014; ath-quant-desk charter).

## Decision
- The criteria in `gate.yaml` `research:` are copied into each strategy card and hashed
  into the ledger (`preregistration`) before any stage runs.
- The most recent 20% of sessions is sealed once per data mode (`holdout.yaml`). Only
  V6 reads it, once per strategy revision.
- The ledger is append-only and SHA-256 chained. V5's deflated Sharpe counts **every**
  V1 and V2-sweep trial in it, and PBO is estimated by CSCV over the sweep.
- Changing a criterion needs an ADR in the same PR and applies to the next revision.
  The PR report blocks a criteria change without one.

## Consequences
Strategies tested later face a higher luck line. In the synthetic record that is why
`xsmom_12_1` and `vol_managed_mom` were retired at V5 despite a positive development
Sharpe. That is intended.
