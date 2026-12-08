# DATA_CONTRACT — qualified sources, rights, and snapshot policy (Rev 2)

All candidate sources were **empirically probed from the actual research
machine** on 2026-07-26 (`tools/probe_sources.py`, raw measurements in
`probes/probe_results.json`). Reachability is environment-specific — two
major venues are geo-blocked from this VM — so paper evaluations without
probes are not accepted.

Rev 2 replaces all prior redistribution claims with the per-venue rights
matrix in §2 and makes the snapshot private-by-default (§5).

## 1. Evaluation summary

### 1a. Raw spot market data

| Source | Access | History (probed) | Latency | Rate limits | Cost | Verdict |
|---|---|---|---|---|---|---|
| **Coinbase Exchange API** (`api.exchange.coinbase.com`) | public REST, no key | BTC-USD daily since **2015-07-20**; ETH since 2016-05; 1h/1d granularities | 0.04 s | 10 req/s public | $0 | **PRIMARY spot** |
| **Bitstamp HTTP API** (`www.bitstamp.net/api/v2/ohlc`) | public REST, no key | BTC/USD daily since **2011-09-02** (probed) | 0.46 s | 400 req/10 min documented | $0 | **VALIDATION spot** (independent venue, deeper history) |
| Kraken spot API | public REST, no key | OHLC endpoint capped at 720 candles; full trade tape since 2013-10 (probed) | 0.11 s | tiered counter | $0 | Tertiary cross-check (OHLC cap makes deep daily history awkward) |
| Bitfinex (`api-pub.bitfinex.com`) | public REST | daily since 2013-03 (probed) | 0.18 s | 30 req/min | $0 | Reserve validation |
| Gemini | public REST | **365 days only** (probed) | 0.05 s | — | $0 | Rejected (depth) |
| Binance | public REST | — | — | — | — | **Rejected: HTTP 451 geo-block from this machine** (probed) |
| Bybit | public REST | — | — | — | — | **Rejected: HTTP 403 CloudFront country block** (probed) |
| OKX | public REST, reachable (probed 200) | deep | 0.28 s | 20 req/2s | $0 | **Rejected under the unclear-rights rule** (automated-use terms for this region not clearly stated) |
| Yahoo Finance / scraping | — | — | — | — | — | **Banned by constraint** |

### 1b. Derivatives / funding / open interest (signal data only — no derivative is traded; see PHASE2_SPEC §3)

| Source | Access | History (probed) | Latency | Cost | Verdict |
|---|---|---|---|---|---|
| **Deribit public API** (`/public/get_funding_rate_history`) | public REST, no key | BTC-PERPETUAL hourly realized funding; a 2019 window returned full data (720 hourly points) → history since ~2019 via pagination; ETH-PERPETUAL similar | 0.49 s | $0 | **PRIMARY funding (realized `interest_1h` only; §4)** |
| Kraken Futures (`/api/v4/historicalfundingrates`) | public REST, no key | **only ~1 trailing year** returned (2025-07 → now, probed) | 0.46 s | $0 | **Post-unlock sanity source only.** Its API cannot cover 2023–24; it is *not* a validation source for any hypothesis. It may be consulted solely as a recent/holdout-era sanity check *after* the holdout unlock, and never informs selection. |
| Binance futures (`fapi.binance.com`) | — | — | — | — | Rejected: HTTP 451 (probed) |
| Open interest / liquidations (aggregators) | free tiers | — | — | — | Rejected (rights unclear on free tiers); hypotheses must not require OI |

### 1c. Macro / alternative / reference data

| Source | Access | Notes | Verdict |
|---|---|---|---|
| CoinMetrics Community API | free, no key | community terms: non-commercial use with attribution; redistribution restricted | **Reference/cross-check only**, never a strategy input in this phase |
| CoinGecko keyless | free | 365-day cap (probed) | Rejected (depth) |
| Macro (FRED etc.) | — | Out of scope for the crypto-only track | Deferred |

**Total expected data cost: $0.** No API keys are required for the
qualified set; if a keyed free tier is later added, keys must be
data-read-only and stored outside the repository.

## 2. Per-venue rights matrix

Principle: **no right is claimed that the cited venue terms do not clearly
grant. "Not addressed" is treated as "prohibited".** Terms are captured
(document title, version/retrieval date) in the private snapshot manifest
at freeze time (§5) so every claim is auditable against the exact text
relied upon.

| Venue (terms relied on, retrieved 2026-07-26) | Automated API query of public market data | Private retention for internal research | Raw-data redistribution | Derived-work redistribution |
|---|---|---|---|---|
| Coinbase (Coinbase Developer Platform / Exchange API docs + ToS) | Permitted (documented public market-data endpoints, rate limits published) | Permitted for internal use (not restricted by cited terms) | **Not granted → prohibited** | Aggregated research results/statistics that do not reconstruct the series: not addressed → published only as summary statistics and charts, never bar-level series |
| Bitstamp (Bitstamp API terms) | Permitted (documented public HTTP API) | Permitted for internal use | **Not granted → prohibited** | Same summary-statistics-only policy |
| Kraken spot (Kraken API terms) | Permitted (documented public API) | Permitted for internal use | **Not granted → prohibited** | Same policy |
| Bitfinex (API terms) | Permitted (documented public API) | Permitted for internal use | **Not granted → prohibited** | Same policy |
| Deribit (API documentation + ToS) | Permitted (documented public endpoints) | Permitted for internal use | **Not granted → prohibited** | Same policy |
| Kraken Futures (support/API docs) | Permitted (documented public endpoint) | Permitted for internal use | **Not granted → prohibited** | Same policy |
| CoinMetrics Community (community license) | Permitted, non-commercial with attribution | Permitted, non-commercial | **Explicitly restricted → prohibited** | Attribution required; summary statistics only |

Consequences (binding):

- Published artifacts (repo, ZIP, PR bodies, report) may contain: source
  code, documentation, hashes/manifests, summary statistics, performance
  metrics, and charts that do not allow reconstruction of the underlying
  price/funding series.
- Published artifacts may **not** contain: raw API payloads, OHLCV/funding
  series at bar level, or derived artifacts from which such series are
  recoverable (e.g. cumulative-return series sampled at data frequency).
- The release scanner (RESEARCH_PROTOCOL §9, invariant V4) enforces this
  mechanically before any packaging step.

## 3. Recommendation

- **Primary spot**: Coinbase Exchange (BTC-USD 2015-07→, ETH-USD 2016-05→,
  daily + hourly). Regulated US venue, lowest latency, cleanly documented
  public API, proven reliable across two sessions of use.
- **Independent validation spot**: Bitstamp (separate company, separate
  matching engine, history to 2011). Acceptance gate: daily close-to-close
  return correlation ≥ 0.98 and median absolute close basis ≤ 25 bps on
  the overlap, else investigate before any research proceeds.
- **Primary funding**: Deribit perpetual realized funding history (hourly
  `interest_1h`, ~2019→).
- **Funding sanity (post-unlock only)**: Kraken Futures recent window, as
  scoped in §1b. There is **no** independent 2023–24 funding validation
  source in the qualified set; this is a stated limitation of any
  funding-based hypothesis (see STRATEGY_HYPOTHESES H2 and DECISION_MEMO
  risks).

## 4. Revision policy, availability, and funding-data rules

- Exchange OHLCV candles are **unrevised** after the bar closes, except
  that the *current* (open) bar changes until complete. **Incomplete-candle
  rejection is a testable invariant** (RESEARCH_PROTOCOL §9, V1): ingest
  accepts a bar only if its end time is strictly earlier than the fetch
  wall-clock, both recorded.
- **Canonical availability/decision time — one anchor only**: all data for
  a decision governing UTC day *t+1* must be available at **00:05 UTC of
  day t+1**. Concretely: daily bars for days ≤ *t*, and realized funding
  values with timestamps ≤ **22:00 UTC of day t**. The 22:00 cutoff is the
  default because no evidence has been collected that 23:00-stamped
  realized funding is finalized and retrievable by 00:05; if such evidence
  is later documented (empirically, from this machine), the cutoff may be
  moved — that change would be logged in the trial registry as a protocol
  change.
- **Realized funding only**: the engine may ingest only Deribit
  `get_funding_rate_history` records — timestamped, realized `interest_1h`
  values. Any predicted/estimated/current/next funding field (e.g.
  `funding_8h` from ticker endpoints, "predicted rate" fields anywhere) is
  **prohibited at the loader level** and rejected by a test
  (RESEARCH_PROTOCOL §9, V2). Eight-hour or daily aggregates are computed
  by us from realized hourly values, never taken from a venue field.

## 5. Snapshot policy: private snapshot, public manifest

0. **The canonical Phase 2 repository contains no raw snapshot — ever.**
   Private snapshots live entirely **outside** the repository and are
   referenced only through the `SNAPSHOT_DIR` environment variable.
   `snapshots/`, `private_snapshots/`, and equivalent private-data paths
   are git-ignored as defense-in-depth, and the fail-closed release
   scanner rejects them regardless. The distributable archive is built
   from a clean export of the Phase 2 tree alone (`tools/make_release.py`)
   — never nested inside, or bundled with, the legacy Phase 1 repository.
1. Every raw HTTP payload is written verbatim under
   `$SNAPSHOT_DIR/<version>/raw/<source>/…` (outside the repository) with
   request URL+params, HTTP response timestamp, and fetch wall-clock
   recorded in a sidecar index.
2. At freeze, `SNAPSHOT_MANIFEST.json` records: SHA-256 and byte size of
   every raw file; the **snapshot cut time** (last complete UTC day);
   **fetch identity** (machine description, user-agent string, no account
   — keyless access); and the **terms relied upon** per venue (document
   title, version or retrieval date) backing §2.
3. **Default packaging excludes raw payloads and bar-level derived
   artifacts.** The published repository and ZIP contain the manifest
   (hashes only), code, docs, and summary results — nothing from which the
   underlying series can be reconstructed. The release scanner is
   **fail-closed** (RESEARCH_PROTOCOL §9 V4): only an explicit allowlist
   of file types and paths may enter the archive; all tabular/binary/
   archive formats and unknown extensions are rejected, and permitted JSON
   is rejected if it contains any reconstructable series (repeated
   two-or-more-column numeric records, timestamp+value pairs, or parallel
   numeric arrays). The scan runs on the exact finished ZIP, and a
   checksum-bound attestation is written **adjacent to** the ZIP (never
   inside it).
4. **Private replay path**: the frozen snapshot is retained privately by
   the research owner (outside the published tree). Exact byte-identical
   replay requires access to that private snapshot: set
   `SNAPSHOT_DIR=<private path>` and `OFFLINE=1`, and all loaders serve
   only from it, hard-failing on any miss. Third parties without the
   snapshot can re-fetch from the venues (same code path, `OFFLINE=0`) and
   verify *methodology*; they cannot be guaranteed byte-identical data —
   the manifest hashes let them detect exactly where their re-fetch
   differs.
5. All research runs after the freeze run with `OFFLINE=1`. Any snapshot
   refresh is a new, separately hashed snapshot version; results are
   always reported against a named snapshot version.
6. The holdout period's raw data live in the same frozen snapshot but are
   masked at the loader level per RESEARCH_PROTOCOL §3 (testable
   invariant V3), so "no live downloads" can never become an excuse for
   peeking.
