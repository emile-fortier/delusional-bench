# Market-Data Source Research & Evaluation

Empirical probes run 2026-07-26 from this machine (Canada, residential fiber).
All measurements in `results/probe_results.json`; raw samples in `data/raw/probe/`.
Constraint honored: **no API keys exist on this machine and none were registered** —
only keyless, officially-published endpoints are used. No anti-bot circumvention.

## Summary matrix

| Source | Domain | Access | History | Freshness | Latency | Reliability | Licensing | Leakage risk | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| **Ken French Data Library** | US equity factors + 49 industry portfolios (daily) | Free ZIP/CSV, no key | 1926-07 → 2026-05-29 | ~2 months (monthly refresh) | 0.1–1.1 s | Very high (Dartmouth, 30+ yrs) | Free for research w/ attribution | **Low** — CRSP-based, survivorship-free, includes delistings | **PRIMARY equities** |
| **FRED `fredgraph.csv`** | Macro, rates, FX, credit, vol, indices | Free CSV, no key | Varies (1954+ for T-bills) | 1–3 days (daily series); FX weekly | 0.02–0.12 s | Very high (St. Louis Fed) | Public-domain / FRED redistribution terms; personal research OK | **Medium** — revised series (CPI, UNRATE) need publication lags; market series (yields, VIX) unrevised | **PRIMARY macro/rates/FX** |
| **Coinbase Exchange API** | Crypto OHLCV (daily & intraday) | Free public REST, no key | BTC 2015-07-20+, ETH 2016-05-18+ | Real-time | 0.05–0.12 s | High (regulated US exchange) | Public market-data endpoints, documented for programmatic use | **Low** — actual venue prices | **PRIMARY crypto** |
| **Binance API** | Crypto OHLCV | Free public REST | BTCUSDT 2017-08+ | Real-time | 0.2–0.4 s | High | Public market-data endpoints | Low | **Validation crypto #1** |
| **Kraken API** | Crypto OHLCV | Free public REST | 720-candle cap on OHLC endpoint | Real-time | 0.14–0.29 s | High | Public API | Low | **Validation crypto #2** (recent window) |
| **CBOE `cdn.cboe.com`** | VIX index history | Free CSV | 1990-01 → 2026-07-24 | 1 day | 0.23 s | High (exchange-official) | Free download, personal use | Low (index, unrevised) | **Validation for FRED VIXCLS** |
| Stooq | Equity/ETF OHLCV | ~~Free CSV~~ **now behind SHA-256 proof-of-work JS challenge** | n/a | n/a | n/a | **Failed** | Circumventing anti-bot = ToS violation → rejected | n/a | **REJECTED (blocked)** |
| Yahoo Finance (yfinance) | Equity/ETF OHLCV | Unofficial API | deep | real-time | n/a | Fragile (frequent breakage) | **ToS gray area (automated access of unofficial endpoints)** | Medium (adjusted-close rewrites history) | **REJECTED (ToS risk)** |
| Tiingo / Alpha Vantage / Polygon / Nasdaq Data Link | Equities+ | Free tier **requires API key registration** | deep | real-time | n/a | Good | Fine w/ key | Low | Documented; unusable without registering accounts |
| ICE BofA credit OAS via FRED (`BAMLH0A0HYM2`) | Credit spreads | Keyless CSV **hard-capped to trailing 3 y** (ICE licensing) | 2023-07+ only | 1 day | fast | High | Restricted | Low | Rejected for features (too short); replaced by Moody's |
| Moody's Baa/Aaa daily yields via FRED (`DBAA`,`DAAA`) | Credit | Free CSV | 1983/1986+ | 1 day | fast | High | FRED terms | Low | **Credit-spread feature** (Baa − 10Y = classic default spread) |
| S&P 500 / DJIA levels via FRED | Equity index | Keyless CSV capped to trailing 10 y (S&P DJI licensing) | 2016-07+ | 1 day | fast | High | Restricted | Low | Validation only; NASDAQCOM (1971+) is the full-history index |
| Ken French momentum factor (`F-F_Momentum_Factor_daily`) | Factor benchmark | Free | 1926-11 → 2026-05 | ~2 months | fast | Very high | Research use | Low | Benchmark/validation |

## Detailed findings

### 1. Equities & ETFs
- **Stooq is no longer keyless-scriptable**: `https://stooq.com/q/d/l/?s=spy.us&i=d`
  returns a JavaScript SHA-256 proof-of-work challenge page (Anubis-style).
  Bypassing it programmatically would defeat an explicit anti-bot control —
  ruled out on ToS grounds. This changed the design: instead of an ETF-ticker
  universe, the equity cross-section comes from the **Ken French 49 Industry
  Portfolios (daily, value-weighted)**, which is *better* for research:
  - CRSP-quality total returns (dividends + delistings included) → **no
    survivorship bias**, unlike any ETF list chosen today.
  - 100 years of daily data; 49 industries ≈ investable via sector ETFs today
    (cost model applied accordingly).
  - Two caveats, documented in the report: (a) portfolio returns are not
    directly tradable instruments (we model realistic ETF-level costs on
    them); (b) data ends 2026-05-29 (monthly refresh cadence).
- Index-level features: NASDAQCOM (1971+, full) from FRED; SP500 capped to
  10 y by licensing → used only to cross-validate the French market factor.

### 2. Cryptocurrency
- **Coinbase Exchange** (`api.exchange.coinbase.com/products/<id>/candles`):
  daily candles, 300 per request (paginated), UTC. 402 online USD pairs.
  BTC-USD since 2015-07-20; ETH-USD since 2016-05-18. Includes PAXG-USD
  (tokenized gold, 2020+) — doubles as a gold proxy since FRED's LBMA gold
  series was discontinued.
- **Binance** (`api.binance.com/api/v3/klines`): 1000 candles/request,
  BTCUSDT since 2017-08-17. Reachable from this network. USDT quote ≠ USD —
  small basis vs Coinbase; used for cross-validation, divergence quantified.
- **Kraken**: OHLC endpoint caps at 720 candles → recent-window validation only.
- CoinGecko keyless tier now limits history (365 d) and rates — not needed.

### 3. Macroeconomic data (FRED)
`https://fred.stlouisfed.org/graph/fredgraph.csv?id=<SERIES>` — keyless, fast
(~50 ms), full history for most series. **Empirical gotchas discovered:**
- The CDN (Akamai) **silently stalls unrecognized User-Agents** (custom UA hung
  indefinitely; spoofed browser UA timed out; default `python-requests` and
  `curl` UAs are accepted). Probe scripts pin the honest default UA.
- Licensing caps on redistributed series: S&P 500 / DJIA → trailing 10 y;
  ICE BofA OAS → trailing 3 y. `cosd` param cannot extend them.
- `GOLDPMGBD228NLBM` (LBMA gold) and `WILL5000INDFC` (Wilshire) → 404
  (providers withdrew from FRED).
- **Revision/leakage policy**: only *unrevised, market-based* series are used
  as features (Treasury yields DGS2/10/30, DTB3, T10Y2Y/T10Y3M, VIXCLS,
  DAAA/DBAA, DEX* FX, NASDAQCOM, DCOILWTICO, DTWEXBGS). Revised macro
  aggregates (UNRATE, CPIAUCSL) are excluded from features — the keyless
  endpoint serves *current-vintage* data, which would leak revisions into the
  backtest (ALFRED vintages require an API key). USRECD (NBER recessions) is
  excluded as a feature because recession dating is announced ~1 y late.
- FX H.10 series update **weekly** (staleness up to ~9 days observed) —
  acceptable for backtesting; flagged for any live use.

### 4. Other / derivatives / alternative
- **CBOE VIX history** (exchange-official CSV, 1990+, fresher than FRED by
  1 day) — cross-validates VIXCLS.
- **Ken French factor files** (Mkt-RF, SMB, HML, RF daily 1926+; MOM daily;
  FF5 daily 1963+) — used for the risk-free rate, market baseline, and to
  benchmark our strategies against known factor premia.
- Options surfaces, futures term structures, order-book/alt-data: no
  keyless, ToS-clean source found (CBOE DataShop, OptionMetrics, Databento
  etc. are paid) → out of scope; VIX level/term proxies stand in for
  vol-regime information.

## Cross-validation plan (implemented in pipeline)
| Pair | Check |
|---|---|
| FRED VIXCLS ↔ CBOE VIX_History | daily level diffs |
| French Mkt (Mkt-RF + RF) ↔ FRED SP500 returns (10 y overlap) | corr + tracking diff |
| Coinbase BTC-USD ↔ Binance BTCUSDT | close-to-close return corr + median abs price basis |
| Coinbase BTC-USD ↔ Kraken XBTUSD (720 d) | same |

## Rate-limit / politeness budget
- FRED: ~25 series × 1 CSV each — trivial.
- French: 4 ZIPs, ~10 MB total.
- Coinbase: public limit 10 req/s; we self-cap at 3 req/s with retries —
  BTC history ≈ 14 pages/asset ≈ 100 requests total.
- All raw downloads cached under `data/raw/` so re-runs hit the network 0 times.
