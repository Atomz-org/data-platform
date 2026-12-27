# ADR-0008: Kalman hedge-ratio noise calibrated for log prices

**Status:** accepted · 2026-12 (changed during build-out, before any real-data run)

## Context
`science/kalman.py` follows Chan (2013, ch. 3), whose δ=1e-4 and Ve=1e-3 were set for
raw prices near 60. On log prices (~7–8) the state noise δ·(x²+1) dominates the forecast
variance. The spread z-score then never reached the entry band, and `pairs_kalman`
made no trades.

## Decision
δ=1e-6, Ve=1e-4 — chosen from the scale argument (the innovation's lag-1 autocorrelation
moves from ~0.07, white noise, to ~0.4, a mean-reverting residual) before looking at
any Sharpe. Legs are sized from the hedge ratio at entry and held, not re-hedged daily.

## Consequences
`pairs_kalman` trades. On synthetic data it is still retired at V1, which is correct:
the simulator plants no cointegration.
