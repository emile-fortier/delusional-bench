"""Walk-forward LightGBM forecaster for the industry cross-section.

Design (pre-registered before any validation run):
- Decision dates: month-ends (keeps the panel small and turnover realistic).
- Label: 21-trading-day forward return minus the equal-weight cross-sectional
  mean over tradable industries at the same date (relative return -- the
  portfolio construction is cross-sectional, so the market component is
  noise for ranking).
- Features: per-industry price features (momentum 12-1 / 3m / 1m, vol 63d,
  distance from 252d high) + point-in-time-lagged macro panel
  (features.fred_feature_panel). LightGBM handles missing values natively,
  so series with later inception (VIX 1990, USD index 2006) enter as NaN.
- Fitting: expanding window, retrained once per test year, purged and
  embargoed (dfq.splits.walk_forward_folds on the month-end grid).
- Portfolio: long the top-N predictions, inverse-vol weighted -- identical
  construction to the xsec-momentum baseline so the comparison isolates the
  forecaster.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .features import (dist_from_high, fred_feature_panel, momentum,
                       realized_vol)
from .splits import walk_forward_folds
from .strategies import rebalance_dates, tradable_mask

HORIZON = 21  # trading days; = 1 step on the month-end grid


def build_panel(ind: pd.DataFrame, fred: pd.DataFrame,
                start: str = "1990-01-01") -> tuple[pd.DataFrame, pd.Series]:
    """Returns (X, y) indexed by (date, asset) on month-end decision dates.
    X rows at date t use information available at close(t) only; y is the
    future label used solely for fitting (with purge+embargo downstream)."""
    cal = ind.index
    mask = tradable_mask(ind)
    feats = {
        "mom_12_1": momentum(ind, 252, 21),
        "mom_3m": momentum(ind, 63, 0),
        "mom_1m": momentum(ind, 21, 0),
        "vol_63": realized_vol(ind, 63),
        "dd_252": dist_from_high(ind, 252),
    }
    macro = fred_feature_panel(fred, cal)

    idx = (1.0 + ind.fillna(0.0)).cumprod()
    fwd = idx.shift(-HORIZON) / idx - 1.0
    fwd = fwd.where(mask)
    label = fwd.sub(fwd.mean(axis=1), axis=0)

    rd = rebalance_dates(cal, "M")
    rd = rd[rd >= pd.Timestamp(start)]

    x_parts = {k: v.loc[rd].where(mask.loc[rd]).stack() for k, v in feats.items()}
    x = pd.DataFrame(x_parts)
    for col in macro.columns:
        x[f"macro_{col}"] = macro[col].loc[rd].reindex(
            x.index, level=0).to_numpy()
    y = label.loc[rd].stack().reindex(x.index)
    keep = x[list(feats)].notna().all(axis=1)  # price features must exist
    return x[keep], y[keep]


def walk_forward_predict(x: pd.DataFrame, y: pd.Series, test_years: list[int],
                         params: dict, feature_subset: list[str] | None = None,
                         seed: int = 7) -> pd.Series:
    """Yearly-retrained expanding-window predictions for `test_years`."""
    import lightgbm as lgb

    dates = x.index.get_level_values(0).unique().sort_values()
    folds = walk_forward_folds(dates, test_years, label_horizon=2, embargo=1,
                               min_train=60)
    cols = feature_subset or list(x.columns)
    preds = []
    for fold in folds:
        tr = x.index.get_level_values(0).isin(fold.train_idx)
        te = x.index.get_level_values(0).isin(fold.test_idx)
        fit_mask = tr & y.notna().to_numpy()
        model = lgb.LGBMRegressor(random_state=seed, deterministic=True,
                                  force_row_wise=True, n_jobs=2, verbose=-1,
                                  **params)
        model.fit(x.loc[fit_mask, cols], y[fit_mask])
        preds.append(pd.Series(model.predict(x.loc[te, cols]), index=x.index[te]))
    return pd.concat(preds).sort_index()


def top_n_portfolio(pred: pd.Series, ind: pd.DataFrame, top_n: int = 10,
                    vol_window: int = 63) -> pd.DataFrame:
    """Decisions frame from (date, asset) scores: long top-N, inverse vol."""
    vol = realized_vol(ind, vol_window)
    score = pred.unstack()
    decisions = {}
    for t, row in score.iterrows():
        m = row.dropna()
        w = pd.Series(0.0, index=ind.columns)
        if len(m) >= top_n:
            top = m.nlargest(top_n).index
            iv = (1.0 / vol.loc[t, top]).replace([np.inf, -np.inf], np.nan).dropna()
            if iv.sum() > 0:
                w.loc[iv.index] = iv / iv.sum()
        decisions[t] = w
    return pd.DataFrame(decisions).T.astype(float)
