"""A daily, vectorised, look-ahead-free backtester for NSE cash equities.

Timing — the one thing a backtester must get right:

* A strategy returns target weights `W[t]` computed from information up to and
  including the close of session `t`.
* They are executed at the **open of `t+1`**. So on session `d`:
    - the overnight move `O[d]/C[d-1] - 1` is earned by the weights held going
      into `d`, which were executed at the open of `d-1`: `W[d-2]`;
    - the intraday move `C[d]/O[d] - 1` is earned by the weights executed at
      the open of `d`: `W[d-1]`;
    - costs are paid on `|W[d-1] - W[d-2]|`, at the open of `d`.
* Weights are fractions of equity. Long-only by default: NSE cash equity cannot
  be held short overnight, so a strategy that needs shorts declares
  `requires_fno` and is backtested long-short for research only.

`tests/test_no_lookahead.py` proves the timing property for every strategy:
changing any price after `t` never changes a weight at or before `t`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from trading_india.backtest.costs import CostModel


@dataclass
class BacktestResult:
    returns: pd.Series          # net daily returns
    gross: pd.Series
    costs: pd.Series
    turnover: pd.Series         # sum |dW| executed at each open
    weights: pd.DataFrame       # weights in force intraday (executed at that open)
    trades: int
    meta: dict = field(default_factory=dict)

    @property
    def equity(self) -> pd.Series:
        return (1 + self.returns).cumprod()


def run(weights: pd.DataFrame, open_: pd.DataFrame, close: pd.DataFrame,
        costs: CostModel, long_only: bool = True) -> BacktestResult:
    """Backtest target weights over aligned wide panels (index = sessions)."""
    cols = weights.columns
    open_, close = open_.reindex(columns=cols), close.reindex(columns=cols)
    w = weights.reindex(index=close.index).fillna(0.0).astype(float)
    if long_only:
        w = w.clip(lower=0.0)
    gross_lev = w.abs().sum(axis=1)
    over = gross_lev > 1.0 + 1e-9
    if over.any():  # never lever: scale any day above 100% gross back to 100%
        w.loc[over] = w.loc[over].div(gross_lev[over], axis=0)

    prev_close = close.shift(1)
    overnight = (open_ / prev_close - 1).fillna(0.0)
    intraday = (close / open_ - 1).fillna(0.0)

    w_exec = w.shift(1).fillna(0.0)       # executed at today's open
    w_carry = w.shift(2).fillna(0.0)      # carried overnight into today
    gross = (w_carry * overnight).sum(axis=1) + (w_exec * intraday).sum(axis=1)

    dw = (w_exec - w_carry)
    buys = dw.clip(lower=0.0).sum(axis=1)
    sells = (-dw).clip(lower=0.0).sum(axis=1)
    n_sells = (dw < -1e-12).sum(axis=1)
    cost = (buys * (costs.buy_rate + costs.slippage)
            + sells * (costs.sell_rate + costs.slippage)
            + n_sells * costs.dp_charge_inr / max(costs.capital_inr, 1.0))
    net = gross - cost
    trades = int((dw.abs() > 1e-12).to_numpy().sum())
    return BacktestResult(returns=net.rename("net"), gross=gross.rename("gross"),
                          costs=cost.rename("costs"), turnover=(buys + sells).rename("turnover"),
                          weights=w_exec, trades=trades,
                          meta={"long_only": long_only, "cost_as_of": costs.as_of,
                                "round_trip": costs.round_trip})


def buy_and_hold(close: pd.Series) -> pd.Series:
    """Close-to-close returns of holding one series — the V5 benchmark."""
    return close.pct_change().fillna(0.0).rename("buy_and_hold")


def rebalance_mask(index: pd.DatetimeIndex, freq: str) -> np.ndarray:
    """True on the last session of each period: D daily, W weekly, M monthly."""
    if freq == "D":
        return np.ones(len(index), dtype=bool)
    key = {"W": index.isocalendar().week.to_numpy() + 100 * index.isocalendar().year.to_numpy(),
           "M": index.month + 100 * index.year}[freq]
    key = np.asarray(key)
    return np.append(key[1:] != key[:-1], True)


def hold_between_rebalances(target: pd.DataFrame, freq: str) -> pd.DataFrame:
    """Keep weights fixed except on rebalance sessions (forward-filled)."""
    mask = rebalance_mask(pd.DatetimeIndex(target.index), freq)
    held = target.astype(float).fillna(0.0)  # no view at a rebalance = no position
    held.loc[~mask] = np.nan
    return held.ffill().fillna(0.0)
