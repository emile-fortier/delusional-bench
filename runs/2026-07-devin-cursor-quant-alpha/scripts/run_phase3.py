"""Phase 3: rule-based strategies and baselines on train + validation.

Holdout (2023+) P&L is intentionally not computed or written here; the
one-shot evaluation lives in scripts/run_holdout.py (Phase 5).

Outputs:
  results/phase3_backtests.json   per-strategy stats on train / validation
  results/figures/phase3_*.png    equity curves (train+validation only)
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "2")

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dfq import data, registry, strategies as st  # noqa: E402
from dfq.backtest import run_backtest  # noqa: E402
from dfq.metrics import ann_stats, stationary_bootstrap_sharpe_ci  # noqa: E402
from dfq.splits import VAL_END, segment_masks  # noqa: E402

FIGS = ROOT / "results" / "figures"
FIGS.mkdir(parents=True, exist_ok=True)

# Primary study window: industry data are fed from 1960 (pre-1960 history has
# multi-month mid-sample industry dropouts, e.g. Rubbr 1929-30) and stats are
# reported from 1962, after the 252+21-day feature warmup.
FEED_START = pd.Timestamp("1960-01-01")
EVAL_START = pd.Timestamp("1962-01-01")


def evaluate(name: str, result, rf, out: dict, params: dict,
             phase: str = "phase3", selectable: bool = True) -> None:
    """Record train/validation stats only; never touches holdout."""
    masks = segment_masks(result.pnl.index)
    out[name] = {"params": params}
    for seg in ("train", "validation"):
        pnl = result.pnl[masks[seg] & (result.pnl.index >= EVAL_START)]
        stats = ann_stats(pnl, rf, result.turnover, result.costs)
        if seg == "validation":
            excess = pnl - rf.reindex(pnl.index).fillna(0.0)
            stats["sharpe_ci95"] = stationary_bootstrap_sharpe_ci(excess)
        out[name][seg] = stats
    registry.record_trial(name, phase, params, "validation",
                          out[name]["validation"], selectable=selectable)
    v = out[name]["validation"]
    print(f"  {name:28s} val sharpe={v['sharpe']:+.2f} "
          f"ann_ret={v['ann_return']:+.1%} mdd={v['max_drawdown']:.1%} "
          f"turn={v.get('ann_turnover', 0):.1f}x")


def main() -> None:
    out: dict = {}
    fac = data.load_factors()
    ind = data.load_industries().loc[FEED_START:]
    rf = data.risk_free(fac)
    mkt = data.market_returns(fac).to_frame()

    print("== baselines ==")
    bh = run_backtest(mkt, st.buy_and_hold(mkt.index, "MKT"), st.ETF_COST_BPS, rf)
    evaluate("market_buyhold", bh, rf, out, {"cost_bps": st.ETF_COST_BPS},
             selectable=False)

    sf = run_backtest(mkt, st.buy_and_hold(mkt.index, "MKT", 0.6),
                      st.ETF_COST_BPS, rf)
    evaluate("sixty_forty_constmix", sf, rf, out,
             {"w_mkt": 0.6, "cost_bps": st.ETF_COST_BPS}, selectable=False)

    ew = run_backtest(ind, st.equal_weight(ind), st.ETF_COST_BPS, rf)
    evaluate("industries_equal_weight", ew, rf, out,
             {"freq": "M", "cost_bps": st.ETF_COST_BPS}, selectable=False)

    print("== candidate strategies (industries) ==")
    tsm_params = {"lookback": 252, "skip": 21, "vol_window": 63,
                  "target_vol": 0.10, "freq": "M", "cost_bps": st.ETF_COST_BPS}
    tsm_dec = st.tsmom_inverse_vol(ind)
    tsm = run_backtest(ind, tsm_dec, st.ETF_COST_BPS, rf)
    evaluate("industries_tsmom_voltgt", tsm, rf, out, tsm_params)

    xs_params = {"lookback": 252, "skip": 21, "top_n": 10, "vol_window": 63,
                 "freq": "M", "cost_bps": st.ETF_COST_BPS}
    xs_dec = st.xsec_momentum(ind)
    xs = run_backtest(ind, xs_dec, st.ETF_COST_BPS, rf)
    evaluate("industries_xsec_mom_top10", xs, rf, out, xs_params)

    print("== crypto sleeve ==")
    cr = data.load_crypto_returns()
    btc_bh = run_backtest(cr[["BTC-USD"]].dropna(),
                          st.buy_and_hold(cr["BTC-USD"].dropna().index, "BTC-USD"),
                          st.CRYPTO_COST_BPS)
    evaluate("btc_buyhold", btc_bh, rf * 0.0, out,
             {"cost_bps": st.CRYPTO_COST_BPS}, selectable=False)

    ct_params = {"lookback": 90, "skip": 7, "vol_window": 30,
                 "target_vol": 0.30, "freq": "W", "cost_bps": st.CRYPTO_COST_BPS}
    ct = run_backtest(cr, st.crypto_tsmom(cr), st.CRYPTO_COST_BPS)
    evaluate("crypto_tsmom_voltgt", ct, rf * 0.0, out, ct_params)

    print("== cost sensitivity (validation, industries tsmom) ==")
    masks = segment_masks(tsm.pnl.index)
    for mult in (0.0, 2.0, 4.0):
        res = run_backtest(ind, tsm_dec, st.ETF_COST_BPS * mult, rf)
        stats = ann_stats(res.pnl[masks["validation"]], rf, res.turnover, res.costs)
        out.setdefault("cost_sensitivity_tsmom", {})[f"{mult}x"] = stats
        registry.record_trial("industries_tsmom_voltgt", "phase3_cost_sens",
                              {**tsm_params, "cost_mult": mult}, "validation",
                              stats, selectable=False)
        print(f"  cost x{mult}: val sharpe={stats['sharpe']:+.2f}")

    (ROOT / "results" / "phase3_backtests.json").write_text(json.dumps(out, indent=1))
    print("wrote results/phase3_backtests.json")

    fig, ax = plt.subplots(figsize=(11, 6))
    for name, res in [("market_buyhold", bh), ("equal_weight", ew),
                      ("tsmom_voltgt", tsm), ("xsec_mom_top10", xs)]:
        pnl = res.pnl[(res.pnl.index >= EVAL_START) & (res.pnl.index <= VAL_END)]
        ax.plot((1 + pnl).cumprod(), label=name, lw=1.0)
    ax.set_yscale("log")
    ax.axvline(pd.Timestamp("2020-01-01"), color="k", ls="--", lw=0.8)
    ax.set_title("Phase 3 equity curves, net of costs (train + validation; "
                 "dashed line = validation start)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGS / "phase3_equity_industries.png", dpi=120)
    print("wrote results/figures/phase3_equity_industries.png")


if __name__ == "__main__":
    main()
