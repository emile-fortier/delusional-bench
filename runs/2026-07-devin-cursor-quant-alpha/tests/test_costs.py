"""Transaction-cost and turnover arithmetic against hand-computed values."""
import pandas as pd
import pytest

from dfq.backtest import run_backtest


def test_hand_computed_single_asset_drift_and_costs():
    cal = pd.date_range("2021-01-01", periods=5, freq="B")
    rets = pd.DataFrame({"A": [0.0, 0.0, 0.10, 0.0, 0.0]}, index=cal)
    dec = pd.DataFrame({"A": [0.5]}, index=[cal[0]])  # 50% target, held forever

    res = run_backtest(rets, dec, cost_bps=100.0)  # 1% per unit turnover

    # bar 1: entry trade 0 -> 0.5, cost = 1% * 0.5
    assert res.turnover.iloc[1] == pytest.approx(0.5)
    assert res.costs.iloc[1] == pytest.approx(0.005)
    # bar 2: asset +10%, weight drifts to .5*1.1/1.05; rebalance back to .5
    drifted = 0.5 * 1.1 / 1.05
    assert res.gross.iloc[2] == pytest.approx(0.05)
    assert res.turnover.iloc[2] == pytest.approx(abs(0.5 - drifted))
    assert res.pnl.iloc[2] == pytest.approx(0.05 - 0.01 * abs(0.5 - drifted))
    # bar 3: no move, no drift, no cost
    assert res.turnover.iloc[3] == pytest.approx(0.0)


def test_two_asset_turnover_includes_both_legs():
    cal = pd.date_range("2021-01-01", periods=6, freq="B")
    rets = pd.DataFrame({"A": 0.0, "B": 0.0}, index=cal)
    dec = pd.DataFrame({"A": [1.0, 0.0], "B": [0.0, 1.0]},
                       index=[cal[0], cal[2]])
    res = run_backtest(rets, dec, cost_bps=10.0)
    # full switch A -> B executes at bar 3: |0-1| + |1-0| = 2 (one-sided sum)
    assert res.turnover.iloc[3] == pytest.approx(2.0)
    assert res.costs.iloc[3] == pytest.approx(10.0 / 1e4 * 2.0)


def test_rf_earned_on_unallocated_capital_and_zero_cost_when_flat():
    cal = pd.date_range("2021-01-01", periods=5, freq="B")
    rets = pd.DataFrame({"A": 0.02}, index=cal)
    rf = pd.Series(0.001, index=cal)
    dec = pd.DataFrame({"A": [0.25]}, index=[cal[0]])
    res = run_backtest(rets, dec, cost_bps=0.0, rf=rf)
    assert res.gross.iloc[0] == pytest.approx(0.001)          # all cash pre-entry
    assert res.gross.iloc[3] == pytest.approx(0.25 * 0.02 + 0.75 * 0.001)
