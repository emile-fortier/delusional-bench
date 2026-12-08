"""Vectorized daily backtester enforcing the timeline in dfq.timeline.

Missing-data policy (strict, loud): asset-return NaNs are allowed only where
the strategy holds (essentially) nothing in that asset -- e.g. industries
before their inception. A held position with no return raises instead of
silently assuming 0%.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .timeline import executed_targets, held_weights

_MISSING_W_TOL = 1e-9


@dataclass
class BacktestResult:
    pnl: pd.Series            # net portfolio return per bar
    gross: pd.Series          # before transaction costs
    costs: pd.Series          # cost drag per bar (>= 0)
    turnover: pd.Series       # one-sided turnover executed at each close
    weights_held: pd.DataFrame

    def summary_inputs(self) -> dict:
        return {"pnl": self.pnl, "turnover": self.turnover, "costs": self.costs}


def run_backtest(returns: pd.DataFrame, decisions: pd.DataFrame,
                 cost_bps: float, rf: pd.Series | None = None,
                 exec_lag: int = 1) -> BacktestResult:
    """returns: [dates x assets] simple returns, NaN = asset not trading.
    decisions: target weights indexed by decision date (info through that close).
    cost_bps: one-way proportional cost per unit of one-sided turnover.
    rf: per-bar risk-free return for unallocated capital (0 if None).
    """
    cal = returns.index
    if decisions.isna().any().any():
        raise ValueError("decisions contain NaN; strategies must emit explicit 0s")
    w_held = held_weights(decisions, cal, exec_lag)[returns.columns]
    w_exec = executed_targets(decisions, cal, exec_lag)[returns.columns]

    r = returns.to_numpy(dtype=float)
    w = w_held.to_numpy(dtype=float)
    bad = np.isnan(r) & (np.abs(w) > _MISSING_W_TOL)
    if bad.any():
        i, j = np.argwhere(bad)[0]
        raise ValueError(f"held weight on missing return: {returns.columns[j]} "
                         f"@ {cal[i].date()}")
    r0 = np.nan_to_num(r, nan=0.0)

    rf_arr = (rf.reindex(cal).fillna(0.0).to_numpy(dtype=float)
              if rf is not None else np.zeros(len(cal)))
    gross = (w * r0).sum(axis=1) + (1.0 - w.sum(axis=1)) * rf_arr

    drifted = w * (1.0 + r0) / (1.0 + gross)[:, None]
    turnover = np.abs(w_exec.to_numpy(dtype=float) - drifted).sum(axis=1)
    costs = cost_bps / 1e4 * turnover
    pnl = gross - costs

    return BacktestResult(
        pnl=pd.Series(pnl, index=cal, name="pnl"),
        gross=pd.Series(gross, index=cal, name="gross"),
        costs=pd.Series(costs, index=cal, name="costs"),
        turnover=pd.Series(turnover, index=cal, name="turnover"),
        weights_held=w_held,
    )
