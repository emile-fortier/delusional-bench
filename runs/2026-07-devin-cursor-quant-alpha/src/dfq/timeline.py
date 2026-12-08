"""Explicit, enforced event timeline for all backtests.

Every strategy in this project follows one strictly causal convention,
implemented *only* here so it can be tested in one place:

  bar s      := the period from close(s-1) to close(s); r[s] is its return.

  decision[t]   target weights computed from information available at or
                before close(t)  (prices through t; FRED values already
                publication-lagged by features.align_pit).
  execution     the NEXT legal trade is at close(t + exec_lag) with
                exec_lag >= 1 trading day (we only have daily closes, so
                "next close" is the earliest non-anticipative fill).
  holding       weights set at close(s-1) are held during bar s:
                    w_held[s] = decision[s - exec_lag - 1]
  P&L           gross[s] = sum_i w_held[s, i] * r[s, i]
                         + (1 - sum_i w_held[s, i]) * rf[s]
  costs         the trade at close(s) (implementing decision[s - exec_lag])
                moves the portfolio from its *drifted* weights to the new
                targets; its cost is charged at time s, i.e. inside pnl[s]:
                    drifted[s]  = w_held[s] * (1 + r[s]) / (1 + gross[s])
                    turnover[s] = sum_i |target_exec[s, i] - drifted[s, i]|
                    pnl[s]      = gross[s] - cost_rate * turnover[s]

So with the default exec_lag = 1: a decision made at close(t) is executed at
close(t+1) (cost hits pnl[t+1]) and first earns market returns during bar
t+2. Nothing in pnl[s] depends on any decision later than s-1 or any return
later than s.
"""
from __future__ import annotations

import pandas as pd


def held_weights(decisions: pd.DataFrame, calendar: pd.DatetimeIndex,
                 exec_lag: int = 1) -> pd.DataFrame:
    """Weights held during each bar of `calendar` under the convention above.

    `decisions` is indexed by decision date (a subset of `calendar`); targets
    persist until changed (forward-filled). Bars before the first executable
    decision hold zero.
    """
    if exec_lag < 1:
        raise ValueError("exec_lag must be >= 1: same-close execution of a "
                         "close-information signal is not causal")
    if not decisions.index.isin(calendar).all():
        raise ValueError("decision dates must lie on the returns calendar")
    targets = decisions.reindex(calendar).ffill().fillna(0.0)
    return targets.shift(exec_lag + 1).fillna(0.0)


def executed_targets(decisions: pd.DataFrame, calendar: pd.DatetimeIndex,
                     exec_lag: int = 1) -> pd.DataFrame:
    """Targets being implemented by the trade at the close ending each bar."""
    targets = decisions.reindex(calendar).ffill().fillna(0.0)
    return targets.shift(exec_lag).fillna(0.0)
