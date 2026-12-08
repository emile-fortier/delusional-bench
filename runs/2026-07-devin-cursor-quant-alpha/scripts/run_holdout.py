"""Phase 5: ONE-SHOT holdout evaluation (2023-01-01 -> end of data).

Runs exactly the strategies frozen in results/holdout_preregistration.json.
Refuses to run twice (delete results/holdout_results.json consciously and
note it in the report if a rerun is ever needed -- reruns of this script on
the frozen data are deterministic, so a rerun can only reproduce, not shop).

Outputs:
  results/holdout_results.json
  results/figures/holdout_equity.png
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
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dfq import data, ml, registry, strategies as st  # noqa: E402
from dfq.backtest import run_backtest  # noqa: E402
from dfq.metrics import (ann_stats, deflated_sharpe,  # noqa: E402
                         stationary_bootstrap_sharpe_ci)
from dfq.splits import HOLDOUT_START, segment_masks  # noqa: E402

OUT = ROOT / "results" / "holdout_results.json"
FIGS = ROOT / "results" / "figures"
FEED_START = pd.Timestamp("1985-01-01")
HOLDOUT_YEARS = [2023, 2024, 2025, 2026]


def holdout_stats(res, rf, n_trials: int, trial_sr_std_daily: float) -> dict:
    mask = segment_masks(res.pnl.index)["holdout"]
    pnl = res.pnl[mask]
    stats = ann_stats(pnl, rf, res.turnover, res.costs)
    excess = pnl - rf.reindex(pnl.index).fillna(0.0)
    stats["sharpe_ci95"] = stationary_bootstrap_sharpe_ci(excess)
    stats["deflated_sharpe"] = deflated_sharpe(excess, n_trials,
                                               trial_sr_std_daily)
    stats["yearly_sharpe"] = {
        str(yr): (float(g.mean() / g.std() * np.sqrt(252)) if g.std() > 0 else 0.0)
        for yr, g in excess.groupby(excess.index.year)}
    return stats


def main() -> None:
    if OUT.exists() and "--reproduce" not in sys.argv:
        raise SystemExit("holdout_results.json already exists -- the holdout "
                         "is one-shot. Use --reproduce to regenerate the "
                         "identical result from the frozen data.")
    prereg = json.loads((ROOT / "results" / "holdout_preregistration.json")
                        .read_text())
    n_trials = registry.n_selection_trials()
    sharpes = registry.selection_sharpes()
    trial_sr_std_daily = float(np.std(sharpes) / np.sqrt(252)) if len(sharpes) > 2 else None
    print(f"trial registry: {n_trials} selection trials "
          f"(ann-Sharpe std {np.std(sharpes):.3f})")

    fac = data.load_factors()
    ind = data.load_industries().loc[FEED_START:]
    rf = data.risk_free(fac)
    fred = data.load_fred()
    mkt = data.market_returns(fac).to_frame()
    cr = data.load_crypto_returns()
    rf0 = rf * 0.0

    results: dict = {"n_selection_trials": n_trials,
                     "holdout_start": str(HOLDOUT_START.date())}
    curves: dict[str, pd.Series] = {}

    print("== baselines (reference, not selected) ==")
    runs = {
        "market_buyhold": (run_backtest(mkt, st.buy_and_hold(mkt.index, "MKT"),
                                        st.ETF_COST_BPS, rf), rf),
        "sixty_forty_constmix": (run_backtest(mkt, st.buy_and_hold(mkt.index, "MKT", 0.6),
                                              st.ETF_COST_BPS, rf), rf),
        "industries_equal_weight": (run_backtest(ind, st.equal_weight(ind),
                                                 st.ETF_COST_BPS, rf), rf),
        "btc_buyhold": (run_backtest(cr[["BTC-USD"]].dropna(),
                                     st.buy_and_hold(cr["BTC-USD"].dropna().index,
                                                     "BTC-USD"),
                                     st.CRYPTO_COST_BPS), rf0),
    }
    for name, (res, rfx) in runs.items():
        stats = holdout_stats(res, rfx, 1, None)  # baselines: no selection
        results[name] = {"kind": "baseline", "holdout": stats}
        curves[name] = res.pnl
        print(f"  {name:28s} holdout sharpe={stats['sharpe']:+.2f} "
              f"ann_ret={stats['ann_return']:+.1%}")

    print("== pre-registered candidates ==")
    for spec in prereg["strategies"]:
        name, kind, params = spec["name"], spec["kind"], dict(spec["params"])
        if kind == "rule":
            fn = (st.tsmom_inverse_vol if "tsmom" in name else st.xsec_momentum)
            dec = fn(ind, **{k: v for k, v in params.items() if k != "cost_bps"})
            res = run_backtest(ind, dec, st.ETF_COST_BPS, rf)
            rfx = rf
        elif kind == "rule_crypto":
            dec = st.crypto_tsmom(cr, **{k: v for k, v in params.items()
                                         if k != "cost_bps"})
            res = run_backtest(cr, dec, st.CRYPTO_COST_BPS)
            rfx = rf0
        elif kind == "ml":
            lgb_params = {k: v for k, v in params.items()
                          if k not in ("feature_set", "top_n", "cost_bps")}
            fs = None if params["feature_set"] == "all" else \
                ["mom_12_1", "mom_3m", "mom_1m", "vol_63", "dd_252"]
            x, y = ml.build_panel(ind, fred)
            pred = ml.walk_forward_predict(x, y, HOLDOUT_YEARS, lgb_params, fs)
            dec = ml.top_n_portfolio(pred, ind, top_n=params["top_n"])
            res = run_backtest(ind, dec, st.ETF_COST_BPS, rf)
            rfx = rf
        stats = holdout_stats(res, rfx, n_trials, trial_sr_std_daily)
        results[name] = {"kind": kind, "params": params, "holdout": stats}
        curves[name] = res.pnl
        d = stats["deflated_sharpe"]
        print(f"  {name:28s} holdout sharpe={stats['sharpe']:+.2f} "
              f"ci95=({stats['sharpe_ci95'][0]:+.2f},{stats['sharpe_ci95'][1]:+.2f}) "
              f"DSR={d['dsr']:.2f}")
        if kind == "ml":
            print("  -- ml cost sensitivity (reporting only) --")
            for mult in (2.0, 4.0):
                res_c = run_backtest(ind, dec, st.ETF_COST_BPS * mult, rf)
                s = ann_stats(res_c.pnl[segment_masks(res_c.pnl.index)["holdout"]],
                              rf, res_c.turnover, res_c.costs)
                results[name][f"holdout_cost_{mult}x"] = s
                print(f"     cost x{mult}: sharpe={s['sharpe']:+.2f}")

    OUT.write_text(json.dumps(results, indent=1))
    print(f"wrote {OUT.relative_to(ROOT)}")

    fig, ax = plt.subplots(figsize=(11, 6))
    for name, pnl in curves.items():
        h = pnl[pnl.index >= HOLDOUT_START]
        if "crypto" in name or "btc" in name:
            continue
        ax.plot((1 + h).cumprod(), label=name, lw=1.1)
    ax.set_title("One-shot holdout (2023+), net of costs -- industries book")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGS / "holdout_equity.png", dpi=120)
    print("wrote results/figures/holdout_equity.png")


if __name__ == "__main__":
    main()
