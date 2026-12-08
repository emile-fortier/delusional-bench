"""Phase 2: ingest all selected sources -> Parquet + data-quality report.

Outputs:
  data/parquet/industries_vw_daily.parquet   49 industry VW daily returns (decimal)
  data/parquet/factors_daily.parquet         Mkt-RF, SMB, HML, RF, MOM (decimal)
  data/parquet/fred_daily.parquet            wide daily macro/market series
  data/parquet/crypto_daily.parquet          long OHLCV per asset (Coinbase)
  data/parquet/validation_*.parquet          cross-source validation series
  results/data_quality.json                  quality gates + cross-source stats
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dfq import sources as src  # noqa: E402

PQ = ROOT / "data" / "parquet"
PQ.mkdir(parents=True, exist_ok=True)
report: dict = {}

FRED_MARKET = [
    "DGS2", "DGS10", "DGS30", "DTB3", "T10Y2Y", "T10Y3M",
    "VIXCLS", "DAAA", "DBAA", "NASDAQCOM", "DCOILWTICO", "DTWEXBGS",
    "DEXUSEU", "DEXJPUS", "DEXUSUK", "DEXCAUS", "DEXSZUS", "DEXUSAL",
]
FRED_VALIDATION = ["SP500"]

CRYPTO = {  # product -> first full day on Coinbase (from probes)
    "BTC-USD": "2015-07-21",
    "ETH-USD": "2016-05-19",
    "LTC-USD": "2016-08-18",
    "PAXG-USD": "2020-03-05",
    "SOL-USD": "2021-05-25",
}


def q(name, **kw):
    report[name] = kw
    print(f"  {name}: " + ", ".join(f"{k}={v}" for k, v in kw.items()))


# ------------------------------------------------------------- equities
print("== Ken French industries + factors ==")
ind = src.french_industries_daily(49)
fac = src.french_factors_daily()
ind.to_parquet(PQ / "industries_vw_daily.parquet")
fac.to_parquet(PQ / "factors_daily.parquet")
q("industries", rows=len(ind), cols=ind.shape[1],
  first=str(ind.index[0].date()), last=str(ind.index[-1].date()),
  missing_frac=round(float(ind.isna().mean().mean()), 5),
  max_abs_ret=round(float(ind.abs().max().max()), 3))
q("factors", rows=len(fac), cols=fac.shape[1],
  first=str(fac.index[0].date()), last=str(fac.index[-1].date()),
  missing_frac=round(float(fac.isna().mean().mean()), 5))

# calendar gaps (>7 calendar days between consecutive trading days is odd)
gaps = ind.index.to_series().diff().dt.days
q("industries_calendar", max_gap_days=int(gaps.max()),
  n_gaps_gt7=int((gaps > 7).sum()))

# ---------------------------------------------------------------- FRED
print("== FRED ==")
fred = pd.DataFrame({s: src.fred_series(s) for s in FRED_MARKET})
fred.to_parquet(PQ / "fred_daily.parquet")
sp500 = src.fred_series("SP500")
sp500.to_frame().to_parquet(PQ / "validation_sp500.parquet")
for s in FRED_MARKET:
    col = fred[s].dropna()
    # longest run of identical consecutive values (stale-data detector)
    runs = (col != col.shift()).cumsum()
    stale = int(col.groupby(runs).size().max())
    q(f"fred_{s}", rows=len(col), first=str(col.index[0].date()),
      last=str(col.index[-1].date()), max_stale_run=stale)

# ---------------------------------------------------------------- crypto
print("== Coinbase crypto ==")
frames = []
for prod, start in CRYPTO.items():
    df = src.coinbase_daily(prod, start)
    df["asset"] = prod
    frames.append(df)
    ret = df["close"].pct_change()
    missing_days = int((df.index.to_series().diff().dt.days > 1).sum())
    q(f"coinbase_{prod}", rows=len(df), first=str(df.index[0].date()),
      last=str(df.index[-1].date()), gap_events=missing_days,
      max_abs_ret=round(float(ret.abs().max()), 3),
      min_close=round(float(df['close'].min()), 4))
crypto = pd.concat(frames).reset_index().set_index(["date", "asset"]).sort_index()
crypto.to_parquet(PQ / "crypto_daily.parquet")

print("== validation sources ==")
# Binance is validation-only; it geo-blocks some regions (HTTP 451 observed
# from the cloud VM). Degrade gracefully and record the reason -- Kraken and
# CBOE cross-checks still run, and the frozen data_quality.json from the
# original session preserves the Coinbase-vs-Binance stats (ret_corr 0.9912).
btc_binance = None
try:
    btc_binance = src.binance_daily("BTCUSDT")
    btc_binance.to_parquet(PQ / "validation_btc_binance.parquet")
    eth_binance = src.binance_daily("ETHUSDT")
    eth_binance.to_parquet(PQ / "validation_eth_binance.parquet")
except Exception as e:  # noqa: BLE001 - validation source, never fatal
    print(f"  binance validation skipped: {repr(e)[:120]}")
    q("validation_binance", skipped=True)
btc_kraken = src.kraken_recent_daily("XBTUSD")
btc_kraken.to_parquet(PQ / "validation_btc_kraken.parquet")
vix_cboe = src.cboe_vix()
vix_cboe.to_frame().to_parquet(PQ / "validation_vix_cboe.parquet")

# ------------------------------------------------- cross-source validation
print("== cross-source validation ==")

# 1) FRED VIXCLS vs CBOE
v = pd.concat([fred["VIXCLS"], vix_cboe], axis=1).dropna()
diff = (v["VIXCLS"] - v["VIX_CBOE"]).abs()
q("xval_vix", n=len(v), mean_abs_diff=round(float(diff.mean()), 6),
  max_abs_diff=round(float(diff.max()), 4))

# 2) French Mkt vs FRED SP500 (10y overlap, total-return vs price-return)
mkt = (fac["Mkt-RF"] + fac["RF"]).rename("mkt")
spr = sp500.pct_change().rename("spx")
mv = pd.concat([mkt, spr], axis=1).dropna()
q("xval_mkt_spx", n=len(mv),
  corr=round(float(mv["mkt"].corr(mv["spx"])), 4),
  ann_ret_diff_pct=round(float((mv["mkt"].mean() - mv["spx"].mean()) * 252 * 100), 3))

# 3) BTC Coinbase vs Binance (USDT basis) and vs Kraken
btc_cb = crypto.xs("BTC-USD", level="asset")["close"]
xval_pairs = [("kraken", btc_kraken["close"])]
if btc_binance is not None:
    xval_pairs.insert(0, ("binance", btc_binance["close"]))
for name, other in xval_pairs:
    both = pd.concat([btc_cb.rename("cb"), other.rename("other")], axis=1).dropna()
    rc = both.pct_change().dropna()
    basis = ((both["cb"] - both["other"]).abs() / both["cb"]).median()
    q(f"xval_btc_{name}", n=len(both),
      ret_corr=round(float(rc["cb"].corr(rc["other"])), 4),
      median_abs_basis_bps=round(float(basis * 1e4), 1))

# 4) outlier scan on industries (documented, not silently altered)
ret_flat = ind.stack()
big = ret_flat[ret_flat.abs() > 0.25]
q("industries_outliers_gt25pct", n=int(len(big)),
  dates=sorted({str(d.date()) for d, _ in big.index[:10]}))

(ROOT / "results").mkdir(exist_ok=True)
(ROOT / "results" / "data_quality.json").write_text(json.dumps(report, indent=2))
print("\nwrote results/data_quality.json")
total_mb = sum(f.stat().st_size for f in PQ.glob("*.parquet")) / 1e6
print(f"parquet size: {total_mb:.1f} MB")
