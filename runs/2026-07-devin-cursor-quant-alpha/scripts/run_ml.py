"""Phase 4: walk-forward LightGBM on the industry cross-section.

Every configuration is evaluated on VALIDATION (2020-2022) only and recorded
in the trial registry. The winner (by net validation Sharpe) plus the
rule-based candidates are pre-registered for the one-shot holdout run in
scripts/run_holdout.py. Holdout data are never touched here.

Outputs:
  results/phase4_ml.json               validation stats for every config
  results/ml_selected_config.json      the frozen winner
  results/holdout_preregistration.json what Phase 5 is allowed to run
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "2")

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dfq import data, ml, registry, strategies as st  # noqa: E402
from dfq.backtest import run_backtest  # noqa: E402
from dfq.metrics import ann_stats, stationary_bootstrap_sharpe_ci  # noqa: E402
from dfq.splits import segment_masks  # noqa: E402

VAL_YEARS = [2020, 2021, 2022]
FEED_START = pd.Timestamp("1985-01-01")  # warmup for 1990+ panel

# Pre-registered grid (fixed before looking at any validation result).
GRID = [{"num_leaves": nl, "learning_rate": lr, "n_estimators": 300,
         "min_child_samples": 100, "subsample": 0.8, "subsample_freq": 1,
         "colsample_bytree": 0.8}
        for nl in (15, 31) for lr in (0.03, 0.1)]
FEATURE_SETS = {
    "all": None,
    "price_only": ["mom_12_1", "mom_3m", "mom_1m", "vol_63", "dd_252"],
}


def main() -> None:
    fac = data.load_factors()
    ind = data.load_industries().loc[FEED_START:]
    rf = data.risk_free(fac)
    fred = data.load_fred()

    print("building panel...")
    x, y = ml.build_panel(ind, fred)
    print(f"  panel: {len(x)} rows, {x.shape[1]} features, "
          f"{x.index.get_level_values(0).nunique()} decision dates")

    out: dict = {}
    best_name, best_sharpe = None, -1e9
    for fs_name, fs_cols in FEATURE_SETS.items():
        for gi, params in enumerate(GRID):
            name = f"lgbm_{fs_name}_g{gi}"
            pred = ml.walk_forward_predict(x, y, VAL_YEARS, params, fs_cols)
            dec = ml.top_n_portfolio(pred, ind)
            res = run_backtest(ind, dec, st.ETF_COST_BPS, rf)
            live = res.weights_held.abs().sum(axis=1) > 0
            pnl = res.pnl[live & segment_masks(res.pnl.index)["validation"]]
            stats = ann_stats(pnl, rf, res.turnover, res.costs)
            trial_params = {**params, "feature_set": fs_name, "top_n": 10,
                            "cost_bps": st.ETF_COST_BPS}
            out[name] = {"params": trial_params, "validation": stats}
            registry.record_trial(name, "phase4_ml", trial_params,
                                  "validation", stats, selectable=True)
            print(f"  {name:22s} val sharpe={stats['sharpe']:+.2f} "
                  f"ann_ret={stats['ann_return']:+.1%} "
                  f"turn={stats['ann_turnover']:.1f}x")
            if stats["sharpe"] > best_sharpe:
                best_sharpe, best_name = stats["sharpe"], name

    winner = {"name": best_name, **out[best_name]}
    excess_note = ("selected purely on net validation Sharpe among "
                   f"{len(out)} pre-registered configs")
    winner["selection_rule"] = excess_note
    (ROOT / "results" / "phase4_ml.json").write_text(json.dumps(out, indent=1))
    (ROOT / "results" / "ml_selected_config.json").write_text(
        json.dumps(winner, indent=1))
    print(f"selected: {best_name} (val sharpe {best_sharpe:+.2f})")

    prereg = {
        "note": "Phase 5 runs exactly these, once, on holdout 2023-01-01+.",
        "strategies": [
            {"name": "industries_tsmom_voltgt", "kind": "rule",
             "params": {"lookback": 252, "skip": 21, "vol_window": 63,
                        "target_vol": 0.10, "freq": "M"}},
            {"name": "industries_xsec_mom_top10", "kind": "rule",
             "params": {"lookback": 252, "skip": 21, "top_n": 10,
                        "vol_window": 63, "freq": "M"}},
            {"name": "crypto_tsmom_voltgt", "kind": "rule_crypto",
             "params": {"lookback": 90, "skip": 7, "vol_window": 30,
                        "target_vol": 0.30, "freq": "W"}},
            {"name": winner["name"], "kind": "ml",
             "params": winner["params"]},
        ],
        "baselines": ["market_buyhold", "sixty_forty_constmix",
                      "industries_equal_weight", "btc_buyhold"],
    }
    (ROOT / "results" / "holdout_preregistration.json").write_text(
        json.dumps(prereg, indent=1))
    print("wrote results/holdout_preregistration.json")


if __name__ == "__main__":
    main()
