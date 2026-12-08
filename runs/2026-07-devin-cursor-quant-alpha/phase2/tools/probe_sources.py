"""Phase 2A data-source qualification probes (no strategy code).

Empirically measures, from THIS research machine: reachability, latency,
history depth, and sample payloads for candidate crypto data sources.
Results feed DATA_CONTRACT.md. One or two polite requests per endpoint,
10 s timeout, honest default User-Agent (lesson from Phase 1: FRED's CDN
stalls spoofed UAs; several exchanges geo-block by IP, which only an
empirical probe reveals).

Usage: uv run python tools/probe_sources.py
Writes: probes/probe_results.json
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

OUT = Path(__file__).resolve().parents[1] / "probes" / "probe_results.json"
S = requests.Session()
results: dict = {"probed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "probes": {}}


def probe(name: str, url: str, params: dict | None = None,
          extract=None) -> None:
    rec: dict = {"url": url, "params": params}
    t0 = time.time()
    try:
        r = S.get(url, params=params, timeout=10)
        rec["latency_s"] = round(time.time() - t0, 3)
        rec["status"] = r.status_code
        if r.ok and extract is not None:
            try:
                rec["extract"] = extract(r.json())
            except Exception as e:  # noqa: BLE001
                rec["extract_error"] = repr(e)[:150]
        elif not r.ok:
            rec["body_head"] = r.text[:120]
    except Exception as e:  # noqa: BLE001
        rec["latency_s"] = round(time.time() - t0, 3)
        rec["error"] = repr(e)[:150]
    results["probes"][name] = rec
    print(f"{name:34s} status={rec.get('status', 'ERR'):>4} "
          f"lat={rec.get('latency_s', '?')}s")
    time.sleep(0.5)


def ts(ms_or_s: float) -> str:
    v = ms_or_s / 1000 if ms_or_s > 1e11 else ms_or_s
    return datetime.fromtimestamp(v, tz=timezone.utc).strftime("%Y-%m-%d")


# ---------------------------------------------------------- spot candles
probe("coinbase_spot_recent",
      "https://api.exchange.coinbase.com/products/BTC-USD/candles",
      {"granularity": 86400},
      lambda j: {"n": len(j), "latest": ts(j[0][0])})
probe("coinbase_spot_depth",
      "https://api.exchange.coinbase.com/products/BTC-USD/candles",
      {"granularity": 86400, "start": "2015-07-20T00:00:00Z",
       "end": "2015-08-20T00:00:00Z"},
      lambda j: {"n": len(j), "earliest": ts(min(r[0] for r in j))})
probe("kraken_spot_ohlc",
      "https://api.kraken.com/0/public/OHLC",
      {"pair": "XBTUSD", "interval": 1440},
      lambda j: {"n": len(next(v for k, v in j["result"].items() if k != "last"))})
probe("kraken_spot_trades_depth",
      "https://api.kraken.com/0/public/Trades",
      {"pair": "XBTUSD", "since": 0},
      lambda j: {"first_trade": ts(float(next(v for k, v in j["result"].items()
                                              if k != "last")[0][2]))})
probe("bitstamp_spot_depth",
      "https://www.bitstamp.net/api/v2/ohlc/btcusd/",
      {"step": 86400, "limit": 5, "start": 1315000000},
      lambda j: {"earliest": ts(int(j["data"]["ohlc"][0]["timestamp"]))})
probe("bitfinex_spot_depth",
      "https://api-pub.bitfinex.com/v2/candles/trade:1D:tBTCUSD/hist",
      {"limit": 5, "start": 0, "sort": 1},
      lambda j: {"earliest": ts(j[0][0])})
probe("gemini_spot",
      "https://api.gemini.com/v2/candles/btcusd/1day",
      None,
      lambda j: {"n": len(j), "earliest": ts(min(r[0] for r in j))})
probe("binance_spot", "https://api.binance.com/api/v3/klines",
      {"symbol": "BTCUSDT", "interval": "1d", "limit": 5})
probe("okx_spot", "https://www.okx.com/api/v5/market/candles",
      {"instId": "BTC-USDT", "bar": "1D", "limit": "5"},
      lambda j: {"code": j.get("code"), "n": len(j.get("data", []))})
probe("bybit_spot", "https://api.bybit.com/v5/market/kline",
      {"category": "spot", "symbol": "BTCUSDT", "interval": "D", "limit": "5"},
      lambda j: {"retCode": j.get("retCode")})

# ------------------------------------- derivatives / funding / open interest
probe("kraken_futures_tickers",
      "https://futures.kraken.com/derivatives/api/v3/tickers", None,
      lambda j: {"n": len(j.get("tickers", []))})
probe("kraken_futures_funding_hist",
      "https://futures.kraken.com/derivatives/api/v4/historicalfundingrates",
      {"symbol": "PF_XBTUSD"},
      lambda j: {"n": len(j.get("rates", [])),
                 "first": j.get("rates", [{}])[0].get("timestamp"),
                 "last": j.get("rates", [{}])[-1].get("timestamp")})
probe("deribit_funding_hist",
      "https://www.deribit.com/api/v2/public/get_funding_rate_history",
      {"instrument_name": "BTC-PERPETUAL",
       "start_timestamp": 1569888000000, "end_timestamp": 1572480000000},
      lambda j: {"n": len(j.get("result", []))})
probe("binance_futures_funding",
      "https://fapi.binance.com/fapi/v1/fundingRate",
      {"symbol": "BTCUSDT", "limit": 5})

# --------------------------------------------- reference / aggregated data
probe("coinmetrics_community",
      "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics",
      {"assets": "btc", "metrics": "ReferenceRateUSD", "frequency": "1d",
       "page_size": 5, "start_time": "2011-01-01"},
      lambda j: {"n": len(j.get("data", [])),
                 "earliest": j.get("data", [{}])[0].get("time")})
probe("coingecko_keyless",
      "https://api.coingecko.com/api/v3/coins/bitcoin/market_chart",
      {"vs_currency": "usd", "days": "365", "interval": "daily"},
      lambda j: {"n": len(j.get("prices", []))})

OUT.parent.mkdir(exist_ok=True)
OUT.write_text(json.dumps(results, indent=1))
print(f"\nwrote {OUT}")
