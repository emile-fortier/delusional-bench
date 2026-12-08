"""Causal feature library.

Price features dated t use only closes/returns through close(t) -- they are
legitimate inputs to decision[t]. FRED features must additionally pass
through `align_pit`, which applies a publication lag (a value *dated* t
appears on the website the next business day at the earliest) before the
series may be read on a trading calendar.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def cum_index(returns: pd.DataFrame | pd.Series):
    """Total-return index built from simple returns (NaN-safe: flat before
    inception)."""
    return (1.0 + returns.fillna(0.0)).cumprod().where(returns.notna())


def momentum(returns: pd.DataFrame, lookback: int, skip: int = 0):
    """Cumulative return over (t-lookback, t-skip]; e.g. 12-1 momentum is
    lookback=252, skip=21. Uses information through close(t) only."""
    idx = (1.0 + returns.fillna(0.0)).cumprod()
    out = idx.shift(skip) / idx.shift(lookback) - 1.0
    # undefined where the asset lacks a full window of real observations
    obs = returns.notna().rolling(lookback).sum()
    return out.where(obs >= lookback - skip)


def realized_vol(returns: pd.DataFrame, window: int = 63):
    return returns.rolling(window, min_periods=window).std() * np.sqrt(TRADING_DAYS)


def dist_from_high(returns: pd.DataFrame, window: int = TRADING_DAYS):
    idx = (1.0 + returns.fillna(0.0)).cumprod()
    out = idx / idx.rolling(window, min_periods=window).max() - 1.0
    return out.where(returns.notna())


def align_pit(series: pd.Series, calendar: pd.DatetimeIndex,
              pub_lag_bdays: int = 1, ffill_limit: int = 10) -> pd.Series:
    """Point-in-time alignment of a FRED-style dated series onto a trading
    calendar.

    A value *dated* business day d is treated as observable from d +
    pub_lag_bdays onward (FRED daily market series appear on the site with
    ~1-business-day lag; see docs/data_sources.md). Staleness is bounded by
    ffill_limit business days (weekly FX series need ~7-9).

    Any transform of the underlying values (changes, momentum) must be
    computed on the native dated series *before* calling this.
    """
    bdays = pd.date_range(series.index.min(), calendar.max(), freq="B")
    grid = series.index.union(bdays)
    on_grid = series.reindex(grid).ffill(limit=ffill_limit).reindex(bdays)
    published = on_grid.shift(pub_lag_bdays)
    # trading calendar is a subset of business days for our equity data;
    # tolerate small mismatches (holidays) via a short forward fill
    return published.reindex(calendar.union(bdays)).ffill(limit=3).reindex(calendar)


def fred_feature_panel(fred: pd.DataFrame, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """The pre-registered macro feature set: unrevised market-based series
    only (revision-prone aggregates were excluded at source-selection time)."""
    native: dict[str, pd.Series] = {}
    native["dgs10"] = fred["DGS10"]
    native["dgs10_chg21"] = fred["DGS10"].ffill(limit=10).diff(21)
    native["slope_10y3m"] = fred["T10Y3M"]
    native["credit_baa10y"] = fred["DBAA"] - fred["DGS10"]
    native["vix"] = fred["VIXCLS"]
    native["vix_chg21"] = fred["VIXCLS"].ffill(limit=10).diff(21)
    native["nasdaq_mom63"] = fred["NASDAQCOM"].ffill(limit=10).pct_change(63)
    native["oil_mom63"] = fred["DCOILWTICO"].ffill(limit=10).pct_change(63)
    native["usd_mom63"] = fred["DTWEXBGS"].ffill(limit=10).pct_change(63)
    return pd.DataFrame({k: align_pit(v.dropna(), calendar) for k, v in native.items()})
