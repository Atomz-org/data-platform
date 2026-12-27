# ADR-0007: The ML target is the triple-barrier meta-label (exit return > 0)

**Status:** accepted · 2026-12 (changed during build-out, before any real-data run)

## Context
The first version trained on "profit-take barrier touched first" (`label == +1`).
With barriers at 1.5σ/1.0σ over 10 sessions that event has a ~13% base rate. A primary
signal sized at P > 0.55 then almost never traded (`ml_meta` made 0 trades), and
accuracy (~0.87) was mostly the base rate.

## Decision
Use López de Prado's meta-label (AFML §3.6): 1 when the triple-barrier exit return is
positive, whether at profit-take or at a vertical barrier in the money. The base rate is
about 50%, so the 0.55 threshold carries information. `science/models.py` builds it; the
label id is `triple_barrier_10d_win`.

## Consequences
This fixed a target definition, not a tuned result. The synthetic ledger was reset
when it changed. Permutation importance moved from `vol_21` (a base-rate proxy) to the
trend features the synthetic market actually plants.
