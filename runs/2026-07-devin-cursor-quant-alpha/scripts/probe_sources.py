"""Phase 1: empirically probe candidate keyless data sources.

Measures: reachability, latency, history depth, row counts, freshness.
Writes:   results/probe_results.json + raw samples under data/raw/probe/

Politeness: single small request per endpoint, 0.5s spacing, UA identifies
this as a research script.
"""
from __future__ import annotations

import io
import json
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "probe"
RAW.mkdir(parents=True, exist_ok=True)
OUT = ROOT / "results" / "probe_results.json"
OUT.parent.mkdir(parents=True, exist_ok=True)

# NOTE: keep requests' default User-Agent. FRED's CDN (Akamai) silently stalls
# unrecognized or browser-mismatched UAs; the honest default works.
S = requests.Session()

results: dict[str, dict] = {}


def probe(name: str, fn):
    t0 = time.time()
    try:
        info = fn()
        info["latency_s"] = round(time.time() - t0, 3)
        info["ok"] = True
    except Exception as e:  # noqa: BLE001 - we want to record all failures
        info = {"ok": False, "error": f"{type(e).__name__}: {e}",
                "latency_s": round(time.time() - t0, 3)}
    results[name] = info
    print(f"[{'OK ' if info['ok'] else 'ERR'}] {name:34s} {info['latency_s']:6.2f}s "
          + (info.get("summary", "") if info["ok"] else info["error"][:100]))
    time.sleep(0.5)


# ---------------------------------------------------------------- FRED CSV
def fred_series(series: str):
    def _f():
        r = S.get("https://fred.stlouisfed.org/graph/fredgraph.csv",
                  params={"id": series}, timeout=30)
        r.raise_for_status()
        lines = r.text.strip().splitlines()
        assert lines[0].lower().startswith("observation_date"), lines[0][:80]
        first, last = lines[1].split(",")[0], lines[-1].split(",")[0]
        n_missing = sum(1 for ln in lines[1:] if ln.rstrip().endswith(",."))
        (RAW / f"fred_{series}.csv").write_text(r.text)
        return {"rows": len(lines) - 1, "first": first, "last": last,
                "missing_vals": n_missing,
                "summary": f"{len(lines)-1:>6} rows  {first} -> {last}"}
    return _f


FRED_SERIES = [
    # rates / curve (not revised; published daily by Fed H.15)
    "DGS2", "DGS10", "DGS30", "T10Y2Y", "DTB3",
    # credit (ICE BofA, daily)
    "BAMLH0A0HYM2", "BAMLC0A0CM",
    # equity indices (S&P/Dow: last 10y only due to licensing; Nasdaq: full)
    "SP500", "NASDAQCOM", "DJIA", "WILL5000INDFC",
    # vol
    "VIXCLS",
    # commodities / dollar
    "DCOILWTICO", "DTWEXBGS", "GOLDPMGBD228NLBM",
    # FX majors (daily, Fed H.10)
    "DEXUSEU", "DEXJPUS", "DEXUSUK", "DEXCAUS", "DEXSZUS", "DEXUSAL",
    # macro (revised series - would need publication lag if used)
    "UNRATE", "CPIAUCSL",
]
for s in FRED_SERIES:
    probe(f"fred:{s}", fred_series(s))


# ---------------------------------------------------- Ken French library
def french(name: str, url_file: str):
    def _f():
        url = ("https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
               + url_file)
        r = S.get(url, timeout=60)
        r.raise_for_status()
        zf = zipfile.ZipFile(io.BytesIO(r.content))
        inner = zf.namelist()[0]
        txt = zf.read(inner).decode("latin-1")
        (RAW / url_file).write_bytes(r.content)
        # find date-looking rows (YYYYMMDD leading)
        rows = [ln for ln in txt.splitlines() if ln[:8].strip().isdigit()
                and len(ln.split(",")[0].strip()) == 8]
        return {"rows": len(rows), "first": rows[0].split(",")[0].strip(),
                "last": rows[-1].split(",")[0].strip(),
                "zip_kb": len(r.content) // 1024,
                "summary": f"{len(rows):>6} rows  {rows[0].split(',')[0].strip()}"
                           f" -> {rows[-1].split(',')[0].strip()}"}
    return _f


probe("french:factors_daily", french("factors", "F-F_Research_Data_Factors_daily_CSV.zip"))
probe("french:mom_daily", french("mom", "F-F_Momentum_Factor_daily_CSV.zip"))
probe("french:49industry_daily", french("ind49", "49_Industry_Portfolios_Daily_CSV.zip"))
probe("french:5factors_daily", french("ff5", "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip"))


# ----------------------------------------------------------- Coinbase
def coinbase_products():
    r = S.get("https://api.exchange.coinbase.com/products", timeout=30)
    r.raise_for_status()
    prods = r.json()
    usd = [p["id"] for p in prods if p["quote_currency"] == "USD"
           and p.get("status") == "online"]
    (RAW / "coinbase_products.json").write_text(json.dumps(prods)[:200000])
    return {"n_products": len(prods), "n_usd_online": len(usd),
            "summary": f"{len(prods)} products, {len(usd)} online USD pairs"}


def coinbase_candles(pair: str, start: str, end: str, label: str):
    def _f():
        r = S.get(f"https://api.exchange.coinbase.com/products/{pair}/candles",
                  params={"granularity": 86400, "start": start, "end": end},
                  timeout=30)
        r.raise_for_status()
        c = r.json()
        assert isinstance(c, list) and c, f"empty/bad: {str(c)[:80]}"
        ts = sorted(x[0] for x in c)
        f = datetime.fromtimestamp(ts[0], tz=timezone.utc).date()
        l = datetime.fromtimestamp(ts[-1], tz=timezone.utc).date()
        return {"rows": len(c), "first": str(f), "last": str(l),
                "summary": f"{len(c):>6} rows  {f} -> {l}  ({label})"}
    return _f


probe("coinbase:products", coinbase_products)
probe("coinbase:BTC-USD_2015", coinbase_candles(
    "BTC-USD", "2015-07-01T00:00:00Z", "2016-04-20T00:00:00Z", "earliest era"))
probe("coinbase:BTC-USD_recent", coinbase_candles(
    "BTC-USD", "2026-06-01T00:00:00Z", "2026-07-26T00:00:00Z", "freshness"))
probe("coinbase:ETH-USD_2016", coinbase_candles(
    "ETH-USD", "2016-05-01T00:00:00Z", "2017-02-15T00:00:00Z", "earliest era"))


# ------------------------------------------------------------- Kraken
def kraken_ohlc(pair: str):
    def _f():
        r = S.get("https://api.kraken.com/0/public/OHLC",
                  params={"pair": pair, "interval": 1440}, timeout=30)
        r.raise_for_status()
        j = r.json()
        assert not j.get("error"), j["error"]
        key = next(k for k in j["result"] if k != "last")
        rows = j["result"][key]
        f = datetime.fromtimestamp(rows[0][0], tz=timezone.utc).date()
        l = datetime.fromtimestamp(rows[-1][0], tz=timezone.utc).date()
        return {"rows": len(rows), "first": str(f), "last": str(l),
                "summary": f"{len(rows):>6} rows  {f} -> {l} (720-cap)"}
    return _f


probe("kraken:XBTUSD", kraken_ohlc("XBTUSD"))
probe("kraken:ETHUSD", kraken_ohlc("ETHUSD"))


# ------------------------------------------------------------- Binance
def binance_klines():
    r = S.get("https://api.binance.com/api/v3/klines",
              params={"symbol": "BTCUSDT", "interval": "1d",
                      "startTime": 0, "limit": 1000}, timeout=30)
    r.raise_for_status()
    k = r.json()
    f = datetime.fromtimestamp(k[0][0] / 1000, tz=timezone.utc).date()
    l = datetime.fromtimestamp(k[-1][0] / 1000, tz=timezone.utc).date()
    return {"rows": len(k), "first": str(f), "last": str(l),
            "summary": f"{len(k):>6} rows  {f} -> {l} (first page)"}


probe("binance:BTCUSDT_klines", binance_klines)


# ---------------------------------------------------------------- CBOE
def cboe_vix():
    r = S.get("https://cdn.cboe.com/api/global/us_indices/daily_prices/"
              "VIX_History.csv", timeout=30)
    r.raise_for_status()
    lines = r.text.strip().splitlines()
    (RAW / "cboe_vix.csv").write_text(r.text)
    return {"rows": len(lines) - 1,
            "first": lines[1].split(",")[0], "last": lines[-1].split(",")[0],
            "summary": f"{len(lines)-1:>6} rows  {lines[1].split(',')[0]}"
                       f" -> {lines[-1].split(',')[0]}"}


probe("cboe:VIX_History", cboe_vix)


# ------------------------------------------------------- Stooq (expected blocked)
def stooq():
    r = S.get("https://stooq.com/q/d/l/", params={"s": "spy.us", "i": "d"},
              timeout=20)
    body = r.text[:400]
    if "Date,Open" in r.text:
        return {"summary": "CSV OK (unexpected - previously PoW-blocked)"}
    raise RuntimeError(f"blocked: HTTP {r.status_code}, body starts: {body[:120]!r}")


probe("stooq:spy.us", stooq)

OUT.write_text(json.dumps(results, indent=2))
print(f"\nwrote {OUT}")
n_ok = sum(1 for v in results.values() if v["ok"])
print(f"{n_ok}/{len(results)} probes OK")
