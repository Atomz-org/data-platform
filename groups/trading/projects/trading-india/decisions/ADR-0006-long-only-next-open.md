# ADR-0006: Long-only cash equity, next-open execution, F&O as research only

**Status:** accepted · 2026-12

## Decision
Weights are decided at the close of t and traded at the open of t+1, so the
overnight return goes to the previous weights. NSE cash equity cannot be held short
overnight. A strategy with a short leg (`pairs_kalman`) sets `requires_fno=True`: it is
backtested long-short on the futures cost schedule and never emits a signal or a
portfolio weight.

## Consequences
The signals and HRP portfolio contain only long-only, validated strategies.
`fct_strategy_signals_daily` is safe to show as a model portfolio for research.
