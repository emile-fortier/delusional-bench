"""Pre-registered strategies (parameters fixed a priori from the approved
plan / standard literature values; every variant actually evaluated on the
validation window is recorded in results/trial_registry.json).

All functions return a decisions DataFrame indexed by decision date whose
row t uses information available at close(t) only. Execution/P&L timing is
applied downstream by dfq.timeline via dfq.backtest.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .features import momentum, realized_vol

ETF_COST_BPS = 5.0     # per side, industries proxied by sector ETFs
CRYPTO_COST_BPS = 25.0  # per side, taker fee + slippage allowance


def rebalance_dates(calendar: pd.DatetimeIndex, freq: str = "M") -> pd.DatetimeIndex:
    return pd.DatetimeIndex(
        pd.Series(calendar, index=calendar).groupby(calendar.to_period(freq)).max())


def tradable_mask(returns: pd.DataFrame, min_history: int = 252,
                  recent_window: int = 21) -> pd.DataFrame:
    """Tradable at decision date t: enough history for features and no
    missing prints in the recent window (guards against mid-sample gaps)."""
    enough = returns.notna().rolling(min_history).sum() >= min_history
    fresh = returns.notna().rolling(recent_window).sum() >= recent_window
    return enough & fresh


def buy_and_hold(calendar: pd.DatetimeIndex, asset: str,
                 weight: float = 1.0) -> pd.DataFrame:
    return pd.DataFrame({asset: weight}, index=calendar[:1].append(calendar[-1:]))


def equal_weight(returns: pd.DataFrame, freq: str = "M") -> pd.DataFrame:
    mask = tradable_mask(returns)
    rd = rebalance_dates(returns.index, freq)
    m = mask.loc[rd]
    w = m.div(m.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    return w.astype(float)


def tsmom_inverse_vol(returns: pd.DataFrame, lookback: int = 252, skip: int = 21,
                      vol_window: int = 63, target_vol: float = 0.10,
                      freq: str = "M") -> pd.DataFrame:
    """Long/flat time-series momentum: hold industries with positive 12-1
    momentum, inverse-vol weighted, scaled so trailing realized portfolio vol
    <= target (no leverage: gross <= 1)."""
    mask = tradable_mask(returns, min_history=lookback + skip)
    mom = momentum(returns, lookback, skip)
    vol = realized_vol(returns, vol_window)
    rd = rebalance_dates(returns.index, freq)

    inv = (1.0 / vol).where(mask & (mom > 0)).fillna(0.0)
    denom = (1.0 / vol).where(mask).fillna(0.0).sum(axis=1)
    base = inv.div(denom.replace(0, np.nan), axis=0).fillna(0.0)

    decisions = {}
    r0 = returns.fillna(0.0)
    for t in rd:
        w = base.loc[t]
        loc = returns.index.get_loc(t)
        if loc >= vol_window and w.abs().sum() > 0:
            past = r0.iloc[loc - vol_window + 1: loc + 1]
            port_vol = float((past @ w).std() * np.sqrt(252))
            scale = min(1.0, target_vol / port_vol) if port_vol > 0 else 0.0
        else:
            scale = 0.0
        decisions[t] = w * scale
    return pd.DataFrame(decisions).T.astype(float)


def xsec_momentum(returns: pd.DataFrame, lookback: int = 252, skip: int = 21,
                  top_n: int = 10, vol_window: int = 63,
                  freq: str = "M") -> pd.DataFrame:
    """Long-only cross-sectional momentum: top-N industries by 12-1 momentum,
    inverse-vol weighted, fully invested."""
    mask = tradable_mask(returns, min_history=lookback + skip)
    mom = momentum(returns, lookback, skip).where(mask)
    vol = realized_vol(returns, vol_window)
    rd = rebalance_dates(returns.index, freq)

    decisions = {}
    for t in rd:
        m = mom.loc[t].dropna()
        if len(m) < top_n:
            decisions[t] = pd.Series(0.0, index=returns.columns)
            continue
        top = m.nlargest(top_n).index
        iv = (1.0 / vol.loc[t, top]).replace([np.inf, -np.inf], np.nan).dropna()
        w = pd.Series(0.0, index=returns.columns)
        if iv.sum() > 0:
            w.loc[iv.index] = iv / iv.sum()
        decisions[t] = w
    return pd.DataFrame(decisions).T.astype(float)


def crypto_tsmom(returns: pd.DataFrame, lookback: int = 90, skip: int = 7,
                 vol_window: int = 30, target_vol: float = 0.30,
                 freq: str = "W") -> pd.DataFrame:
    """Long/flat momentum on the crypto sleeve (7-day calendar, ann=365)."""
    ann = np.sqrt(365)
    mask = tradable_mask(returns, min_history=lookback + skip, recent_window=7)
    mom = momentum(returns, lookback, skip)
    vol = returns.rolling(vol_window, min_periods=vol_window).std() * ann
    rd = rebalance_dates(returns.index, freq)

    inv = (1.0 / vol).where(mask & (mom > 0)).fillna(0.0)
    denom = (1.0 / vol).where(mask).fillna(0.0).sum(axis=1)
    base = inv.div(denom.replace(0, np.nan), axis=0).fillna(0.0)

    decisions = {}
    r0 = returns.fillna(0.0)
    for t in rd:
        w = base.loc[t]
        loc = returns.index.get_loc(t)
        if loc >= vol_window and w.abs().sum() > 0:
            past = r0.iloc[loc - vol_window + 1: loc + 1]
            port_vol = float((past @ w).std() * ann)
            scale = min(1.0, target_vol / port_vol) if port_vol > 0 else 0.0
        else:
            scale = 0.0
        decisions[t] = w * scale
    return pd.DataFrame(decisions).T.astype(float)
