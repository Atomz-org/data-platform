# ADR-0002: Synthetic data by default; one research record per data mode

**Status:** accepted · 2026-12

## Context
CI, reviewers and new contributors need a pipeline that runs offline and gives the same
numbers every time. Research records must never mix simulated and real results: a
synthetic trial counted in a real strategy's deflated Sharpe, or a hold-out boundary
sealed on synthetic dates, would void the real result.

## Decision
`TST_DATA_MODE=synthetic` (default) generates a deterministic market (seed 20161) with
a two-state regime factor, sector factors, persistent latent momentum and lag-1 idio
reversal: real enough to exercise every stage, with *planted* effects. `yahoo` mode uses
NSE end-of-day data. Every row carries `data_mode`; research lives in
`research/<mode>/`, each with its own ledger and hold-out.

## Consequences
Synthetic results show the machinery works, not that any strategy has an edge. The
committed `research/synthetic/` record is a reproducible demonstration. `tst export
data-platform` leaves it out.
