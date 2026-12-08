"""Downloaders for the keyless data sources selected in docs/data_sources.md.

Every raw HTTP payload is cached under data/raw/ so repeated runs are
offline and deterministic. Default requests User-Agent is kept on purpose
(FRED's CDN stalls unknown UAs — see docs/data_sources.md).
"""
from __future__ import annotations

import io
import numpy as np
import json
import os
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
SESSION = requests.Session()

#: DFQ_OFFLINE=1 -> serve every request from data/raw/ regardless of age and
#: hard-fail on cache misses. Guarantees frozen-snapshot reruns never touch
#: the network (exact reproducibility of the submitted results).
OFFLINE = os.environ.get("DFQ_OFFLINE", "") == "1"


def _get(url: str, cache: Path, params: dict | None = None, *, max_age_h: float = 1e9,
         retries: int = 3) -> bytes:
    """GET with on-disk cache. max_age_h controls cache staleness tolerance."""
    if cache.exists():
        if OFFLINE:
            return cache.read_bytes()
        age_h = (time.time() - cache.stat().st_mtime) / 3600
        if age_h < max_age_h:
            return cache.read_bytes()
    if OFFLINE:
        raise RuntimeError(f"DFQ_OFFLINE=1 but no cached copy for {url} ({cache})")
    for attempt in range(retries):
        try:
            r = SESSION.get(url, params=params, timeout=60)
            r.raise_for_status()
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(r.content)
            return r.content
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError("unreachable")


# ------------------------------------------------------------------ FRED
def fred_series(series_id: str) -> pd.Series:
    raw = _get("https://fred.stlouisfed.org/graph/fredgraph.csv",
               RAW / "fred" / f"{series_id}.csv", params={"id": series_id})
    df = pd.read_csv(io.BytesIO(raw), na_values=["."])
    df.columns = ["date", series_id]
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")[series_id].astype(float)


# ------------------------------------------------------ Ken French library
_FRENCH_BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"


def _french_zip_text(zip_name: str) -> str:
    raw = _get(_FRENCH_BASE + zip_name, RAW / "french" / zip_name)
    zf = zipfile.ZipFile(io.BytesIO(raw))
    return zf.read(zf.namelist()[0]).decode("latin-1")


def _parse_french_daily(text: str, section_idx: int = 0) -> pd.DataFrame:
    """Parse a French daily CSV. Files contain 1+ sections separated by
    non-numeric-date lines; section 0 is value-weighted returns."""
    lines = text.splitlines()
    header, blocks, cur = None, [], []
    cur_header = None
    for ln in lines:
        cell0 = ln.split(",")[0].strip()
        if cell0.isdigit() and len(cell0) == 8:
            cur.append(ln)
        else:
            if cur:
                blocks.append((cur_header, cur))
                cur = []
            if "," in ln and not cell0:  # a header row like ",Agric,Food ,..."
                cur_header = ln
    if cur:
        blocks.append((cur_header, cur))
    header, rows = blocks[section_idx]
    cols = ["date"] + [c.strip() for c in header.split(",")[1:]]
    df = pd.read_csv(io.StringIO("\n".join(rows)), names=cols)
    df = df.loc[:, [c for c in df.columns if c]]  # drop empty trailing cols
    df["date"] = pd.to_datetime(df["date"], format="%Y%m%d")
    df = df.set_index("date").astype(float)
    return df.replace([-99.99, -999.0], np.nan).astype(float) / 100.0  # % -> decimal


def french_industries_daily(n: int = 49) -> pd.DataFrame:
    """Value-weighted daily returns for the n-industry portfolios (decimal)."""
    return _parse_french_daily(
        _french_zip_text(f"{n}_Industry_Portfolios_Daily_CSV.zip"), 0)


def french_factors_daily() -> pd.DataFrame:
    """Mkt-RF, SMB, HML, RF (+MOM merged) daily, decimal returns."""
    ff = _parse_french_daily(
        _french_zip_text("F-F_Research_Data_Factors_daily_CSV.zip"), 0)
    mom = _parse_french_daily(
        _french_zip_text("F-F_Momentum_Factor_daily_CSV.zip"), 0)
    mom.columns = ["MOM"]
    return ff.join(mom, how="left")


# --------------------------------------------------------------- Coinbase
def coinbase_daily(product: str, start: str) -> pd.DataFrame:
    """Full daily OHLCV history for a Coinbase product, paginated 300/request.

    Caches one JSON file per 300-day page; only the final (current) page is
    refetched when stale.
    """
    start_dt = datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
    end_dt = datetime.now(timezone.utc)
    frames = []
    t = start_dt
    while t < end_dt:
        t2 = min(t + timedelta(days=299), end_dt)
        cache = RAW / "coinbase" / f"{product}_{t.date()}_{t2.date()}.json"
        is_final_page = t2 >= end_dt - timedelta(days=1)
        raw = _get(
            f"https://api.exchange.coinbase.com/products/{product}/candles",
            cache,
            params={"granularity": 86400,
                    "start": t.strftime("%Y-%m-%dT00:00:00Z"),
                    "end": t2.strftime("%Y-%m-%dT00:00:00Z")},
            max_age_h=12 if is_final_page else 1e9,
        )
        rows = json.loads(raw)
        if rows:
            df = pd.DataFrame(rows, columns=["ts", "low", "high", "open",
                                             "close", "volume"])
            frames.append(df)
        if not cache.exists() or (time.time() - cache.stat().st_mtime) < 5:
            time.sleep(0.34)  # stay well under 10 req/s public limit
        t = t2
    out = pd.concat(frames, ignore_index=True).drop_duplicates("ts")
    out["date"] = pd.to_datetime(out["ts"], unit="s", utc=True).dt.tz_localize(None)
    out = out.sort_values("date").set_index("date")
    return out[["open", "high", "low", "close", "volume"]].astype(float)


# ---------------------------------------------------------------- Binance
def binance_daily(symbol: str) -> pd.DataFrame:
    """Full daily klines via startTime pagination (1000/request)."""
    frames, start_ms = [], 0
    while True:
        cache = RAW / "binance" / f"{symbol}_{start_ms}.json"
        raw = _get("https://api.binance.com/api/v3/klines", cache,
                   params={"symbol": symbol, "interval": "1d",
                           "startTime": start_ms, "limit": 1000},
                   max_age_h=1e9 if start_ms else 1e9)
        rows = json.loads(raw)
        if not rows:
            break
        df = pd.DataFrame(rows).iloc[:, :6]
        df.columns = ["ts", "open", "high", "low", "close", "volume"]
        frames.append(df)
        if len(rows) < 1000:
            break
        start_ms = rows[-1][0] + 86_400_000
        time.sleep(0.3)
    out = pd.concat(frames, ignore_index=True).drop_duplicates("ts")
    out["date"] = pd.to_datetime(out["ts"], unit="ms", utc=True).dt.tz_localize(None)
    out = out.sort_values("date").set_index("date")
    return out[["open", "high", "low", "close", "volume"]].astype(float)


# ----------------------------------------------------------------- Kraken
def kraken_recent_daily(pair: str) -> pd.DataFrame:
    raw = _get("https://api.kraken.com/0/public/OHLC",
               RAW / "kraken" / f"{pair}.json",
               params={"pair": pair, "interval": 1440}, max_age_h=12)
    j = json.loads(raw)
    key = next(k for k in j["result"] if k != "last")
    df = pd.DataFrame(j["result"][key],
                      columns=["ts", "open", "high", "low", "close",
                               "vwap", "volume", "count"])
    df["date"] = pd.to_datetime(df["ts"].astype(int), unit="s", utc=True).dt.tz_localize(None)
    df = df.set_index("date").sort_index()
    return df[["open", "high", "low", "close", "volume"]].astype(float)


# ------------------------------------------------------------------- CBOE
def cboe_vix() -> pd.Series:
    raw = _get("https://cdn.cboe.com/api/global/us_indices/daily_prices/"
               "VIX_History.csv", RAW / "cboe" / "VIX_History.csv", max_age_h=24)
    df = pd.read_csv(io.BytesIO(raw))
    df.columns = [c.strip().upper() for c in df.columns]
    df["DATE"] = pd.to_datetime(df["DATE"])
    return df.set_index("DATE")["CLOSE"].astype(float).rename("VIX_CBOE")
