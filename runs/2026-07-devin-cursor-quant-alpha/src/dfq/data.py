"""Loaders for the frozen Parquet layer (see scripts/ingest.py).

Asset-calendar policy:
- Industries/factors: NYSE trading days as provided by Ken French; NaN before
  an industry's inception (never forward-filled -- handled by tradable masks).
- Crypto: a 7-days-a-week calendar; isolated missing prints (<= 2 days, two
  known single-day gaps) are bridged by forward-filling the close, which
  yields a 0% return on the gap day and preserves cumulative returns.
- FRED: native business-day dating; use features.align_pit before reading on
  a trading calendar (publication lag + bounded staleness).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PQ = ROOT / "data" / "parquet"

CRYPTO_ASSETS = ("BTC-USD", "ETH-USD", "LTC-USD", "SOL-USD")  # PAXG excluded: short/odd history


def _bridge_short_mid_gaps(df: pd.DataFrame, limit: int = 1) -> pd.DataFrame:
    """Fill mid-sample missing-return runs of <= `limit` days with 0%
    (position carried at last price; cumulative returns preserved). Longer
    dropouts (e.g. Rubbr 1929-30, 310 days) stay NaN and are excluded by
    tradable masks / the backtester's strict guard."""
    started = df.notna().cummax()
    ended = df[::-1].notna().cummax()[::-1]
    mid = df.isna() & started & ended
    out = df.copy()
    for col in df.columns[mid.any()]:
        m = mid[col]
        grp = (m != m.shift()).cumsum()
        for _, run in m[m].groupby(grp[m]):
            if len(run) <= limit:
                out.loc[run.index, col] = 0.0
    return out


def load_industries(bridge_gap_limit: int = 1) -> pd.DataFrame:
    ind = pd.read_parquet(PQ / "industries_vw_daily.parquet")
    return _bridge_short_mid_gaps(ind, bridge_gap_limit)


def load_factors() -> pd.DataFrame:
    return pd.read_parquet(PQ / "factors_daily.parquet")


def market_returns(factors: pd.DataFrame) -> pd.Series:
    return (factors["Mkt-RF"] + factors["RF"]).rename("MKT")


def risk_free(factors: pd.DataFrame) -> pd.Series:
    return factors["RF"]


def load_fred() -> pd.DataFrame:
    return pd.read_parquet(PQ / "fred_daily.parquet")


def load_crypto_returns(assets=CRYPTO_ASSETS, gap_ffill_limit: int = 2) -> pd.DataFrame:
    long = pd.read_parquet(PQ / "crypto_daily.parquet")
    close = long["close"].unstack("asset")[list(assets)]
    full = pd.date_range(close.index.min(), close.index.max(), freq="D")
    close = close.reindex(full).ffill(limit=gap_ffill_limit)
    rets = close.pct_change()
    return rets.where(close.notna())
