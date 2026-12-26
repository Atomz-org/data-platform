# ADR-0004: Costs from a reviewed schedule, always on

**Status:** accepted · 2026-12

## Decision
Every backtest pays the NSE schedule in `config/costs_nse_equity.yaml`:
- delivery: STT 0.1% both sides, exchange and SEBI charges, stamp duty 0.015% on buys,
  GST and the DP charge;
- futures, for `requires_fno` research only: STT on sells, exchange charges and
  brokerage;
- 5 bps slippage a side.

Rates are data, not code. `verify_before_live: true` means a human re-checks every rate
against the current circulars before any real-money use. The file is a maintainer
path in `gate.yaml`. V3 stresses all costs ×2.

## Consequences
Short-horizon ideas mostly fail, which is the honest answer at retail delivery costs.
The futures STT rate (0.05%, Union Budget 2026-27) is to be confirmed before use.
