"""Leakage tests: nothing dated <= t may change when the future changes."""
import numpy as np
import pandas as pd

from dfq import strategies as st
from dfq.backtest import run_backtest
from dfq.features import dist_from_high, momentum, realized_vol

N, CUT = 400, 250  # perturb everything strictly after position CUT


def _panel(seed=0):
    rng = np.random.default_rng(seed)
    cal = pd.date_range("2015-01-01", periods=N, freq="B")
    rets = pd.DataFrame(rng.normal(0.0004, 0.012, size=(N, 6)),
                        columns=list("ABCDEF"), index=cal)
    return rets


def _perturbed(rets):
    out = rets.copy()
    out.iloc[CUT + 1:] = -out.iloc[CUT + 1:] * 1.7 + 0.03
    return out


def test_features_do_not_see_future():
    a, b = _panel(), _perturbed(_panel())
    for fn in (lambda r: momentum(r, 60, 5), lambda r: realized_vol(r, 20),
               lambda r: dist_from_high(r, 100)):
        fa, fb = fn(a), fn(b)
        pd.testing.assert_frame_equal(fa.iloc[:CUT + 1], fb.iloc[:CUT + 1])


def test_strategy_decisions_do_not_see_future():
    a, b = _panel(), _perturbed(_panel())
    kw = dict(lookback=60, skip=5, vol_window=20)
    for fn in (lambda r: st.tsmom_inverse_vol(r, freq="M", **kw),
               lambda r: st.xsec_momentum(r, top_n=2, freq="M", **kw),
               st.equal_weight):
        da, db = fn(a), fn(b)
        cut_date = a.index[CUT]
        pd.testing.assert_frame_equal(da.loc[:cut_date], db.loc[:cut_date])


def test_backtest_pnl_does_not_see_future():
    a, b = _panel(), _perturbed(_panel())
    dec = st.tsmom_inverse_vol(a, lookback=60, skip=5, vol_window=20, freq="M")
    ra = run_backtest(a, dec, cost_bps=5.0)
    rb = run_backtest(b, dec, cost_bps=5.0)
    # pnl[s] may depend on returns up to s only
    pd.testing.assert_series_equal(ra.pnl.iloc[:CUT + 1], rb.pnl.iloc[:CUT + 1])
    pd.testing.assert_series_equal(ra.turnover.iloc[:CUT + 1],
                                   rb.turnover.iloc[:CUT + 1])


def test_strategy_weight_bounds_and_tradability():
    rets = _panel()
    rets.iloc[:100, 0] = np.nan  # asset A starts late
    dec = st.tsmom_inverse_vol(rets, lookback=60, skip=5, vol_window=20, freq="M")
    assert (dec.to_numpy() >= -1e-12).all(), "long/flat must never short"
    assert (dec.sum(axis=1) <= 1 + 1e-9).all(), "no leverage"
    early = dec.loc[:rets.index[100 + 65]]  # before A has 60+5 obs of history
    assert (early["A"] == 0).all(), "no weight on assets without enough history"
