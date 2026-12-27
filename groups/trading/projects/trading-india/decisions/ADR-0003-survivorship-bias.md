# ADR-0003: A static large-cap universe, and the survivorship bias it carries

**Status:** accepted with known bias · 2026-12

## Context
The universe (`transform/seeds/instruments.csv`) is 30 current NIFTY 50 constituents.
Backtesting them from 2016 includes only names that survived and grew into the index,
which biases long-only results upward (most for momentum and low-volatility).

## Decision
Accept it for the first version and say so: the hold-out (most recent 20%) is less
affected, and every report carries the data mode. Fixing it needs point-in-time index
membership (NSE index reconstitution files) as a dated seed, `valid_from`/`valid_to`
roles on membership, and a universe filter in `science/panel.py`.

## Consequences
No real-data result is presented as tradable without a point-in-time rerun. Tracked as
the first real-data follow-up.
