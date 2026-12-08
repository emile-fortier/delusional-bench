"""The timeline convention itself: decision -> next-close execution -> P&L."""
import numpy as np
import pandas as pd
import pytest

from dfq.backtest import run_backtest
from dfq.timeline import executed_targets, held_weights


def _cal(n):
    return pd.date_range("2020-01-01", periods=n, freq="B")


def test_impulse_decision_earns_two_bars_later_and_pays_cost_next_bar():
    cal = _cal(8)
    # constant +1% market so any exposure is visible in pnl
    rets = pd.DataFrame({"A": 0.01}, index=cal)
    dec = pd.DataFrame({"A": [1.0]}, index=[cal[2]])  # decided at close of bar 2

    res = run_backtest(rets, dec, cost_bps=100.0)

    # held weights: zero through bar 3, exposed from bar 4 (= 2 + exec_lag + 1)
    assert (res.weights_held.iloc[:4]["A"] == 0).all()
    assert (res.weights_held.iloc[4:]["A"] == 1.0).all()
    # execution (and its cost) happens at the close of bar 3
    assert res.costs.iloc[3] == pytest.approx(0.01 * 1.0)  # 100 bps * turnover 1
    assert (res.costs.iloc[:3] == 0).all()
    # market pnl first accrues in bar 4
    assert (res.gross.iloc[:4] == 0).all()
    assert res.gross.iloc[4] == pytest.approx(0.01)


def test_exec_lag_zero_is_rejected():
    cal = _cal(5)
    dec = pd.DataFrame({"A": [1.0]}, index=[cal[0]])
    with pytest.raises(ValueError, match="causal"):
        held_weights(dec, cal, exec_lag=0)


def test_decisions_off_calendar_rejected():
    cal = _cal(5)
    dec = pd.DataFrame({"A": [1.0]}, index=[pd.Timestamp("2019-06-01")])
    with pytest.raises(ValueError, match="calendar"):
        held_weights(dec, cal)


def test_targets_persist_until_changed():
    cal = _cal(10)
    dec = pd.DataFrame({"A": [0.5, 0.2]}, index=[cal[1], cal[6]])
    w = held_weights(dec, cal, exec_lag=1)["A"]
    assert (w.iloc[3:8] == 0.5).all()   # first decision in force bars 3..7
    assert (w.iloc[8:] == 0.2).all()    # second decision from bar 8
    x = executed_targets(dec, cal, exec_lag=1)["A"]
    assert x.iloc[2] == 0.5 and x.iloc[7] == 0.2


def test_held_weight_on_missing_return_raises():
    cal = _cal(6)
    rets = pd.DataFrame({"A": [0.0, 0.0, 0.0, np.nan, 0.0, 0.0]}, index=cal)
    dec = pd.DataFrame({"A": [1.0]}, index=[cal[0]])
    with pytest.raises(ValueError, match="missing return"):
        run_backtest(rets, dec, cost_bps=0.0)
