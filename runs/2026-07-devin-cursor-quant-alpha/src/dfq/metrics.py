"""Performance metrics: annualized stats, stationary-bootstrap Sharpe CIs,
and the Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014) computed against
the recorded number of trials in the registry."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sps

TRADING_DAYS = 252
_EULER = 0.5772156649015329


def ann_stats(pnl: pd.Series, rf: pd.Series | None = None,
              turnover: pd.Series | None = None,
              costs: pd.Series | None = None) -> dict:
    pnl = pnl.dropna()
    excess = pnl - (rf.reindex(pnl.index).fillna(0.0) if rf is not None else 0.0)
    t = len(pnl)
    curve = (1.0 + pnl).cumprod()
    dd = curve / curve.cummax() - 1.0
    sd = float(excess.std())
    out = {
        "n_days": t,
        "start": str(pnl.index[0].date()),
        "end": str(pnl.index[-1].date()),
        "ann_return": float(curve.iloc[-1] ** (TRADING_DAYS / t) - 1.0),
        "ann_vol": float(pnl.std() * np.sqrt(TRADING_DAYS)),
        "sharpe": float(excess.mean() / sd * np.sqrt(TRADING_DAYS)) if sd > 0 else 0.0,
        "max_drawdown": float(dd.min()),
        "skew": float(sps.skew(excess)),
        "kurtosis": float(sps.kurtosis(excess, fisher=False)),
        "hit_rate": float((pnl > 0).mean()),
    }
    if turnover is not None:
        out["ann_turnover"] = float(turnover.reindex(pnl.index).mean() * TRADING_DAYS)
    if costs is not None:
        out["ann_cost_drag"] = float(costs.reindex(pnl.index).mean() * TRADING_DAYS)
    return out


def stationary_bootstrap_sharpe_ci(excess: pd.Series, n_boot: int = 2000,
                                   mean_block: int = 21, seed: int = 7,
                                   alpha: float = 0.05) -> tuple[float, float]:
    """Politis-Romano stationary bootstrap CI for the annualized Sharpe."""
    x = excess.dropna().to_numpy()
    n = len(x)
    rng = np.random.default_rng(seed)
    p = 1.0 / mean_block
    srs = np.empty(n_boot)
    for b in range(n_boot):
        idx = np.empty(n, dtype=np.int64)
        idx[0] = rng.integers(n)
        restart = rng.random(n) < p
        for i in range(1, n):
            idx[i] = rng.integers(n) if restart[i] else (idx[i - 1] + 1) % n
        xb = x[idx]
        s = xb.std()
        srs[b] = xb.mean() / s * np.sqrt(TRADING_DAYS) if s > 0 else 0.0
    lo, hi = np.quantile(srs, [alpha / 2, 1 - alpha / 2])
    return float(lo), float(hi)


def deflated_sharpe(excess: pd.Series, n_trials: int,
                    trial_sr_std_daily: float | None = None) -> dict:
    """Probability that the observed Sharpe exceeds the expected maximum
    Sharpe of `n_trials` unskilled trials (all quantities per-day here).

    trial_sr_std_daily: cross-trial std of daily Sharpe ratios; if the
    registry has too few trials to estimate it, a conservative default equal
    to the observed |SR| is used (never 0, which would make SR0 vanish).
    """
    x = excess.dropna().to_numpy()
    t = len(x)
    sr = x.mean() / x.std()
    g3 = sps.skew(x)
    g4 = sps.kurtosis(x, fisher=False)
    if trial_sr_std_daily is None or trial_sr_std_daily <= 0:
        trial_sr_std_daily = max(abs(sr), 1e-4)
    if n_trials > 1:
        z1 = sps.norm.ppf(1 - 1.0 / n_trials)
        z2 = sps.norm.ppf(1 - 1.0 / (n_trials * np.e))
        sr0 = trial_sr_std_daily * ((1 - _EULER) * z1 + _EULER * z2)
    else:
        sr0 = 0.0
    denom = np.sqrt(max(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2, 1e-12))
    dsr = float(sps.norm.cdf((sr - sr0) * np.sqrt(t - 1) / denom))
    return {"sharpe_daily": float(sr), "sr0_daily": float(sr0),
            "n_trials": n_trials, "dsr": dsr}
