# Final Report — Keyless-Data Quant Research System

Fable 5 session `glimmer-cerise`, continued in the cloud from the frozen
Phase-2 snapshot (archive SHA-256 `2e308d66…ad706f`, verified at resume).
All development followed the pre-registered plan in `docs/PLAN.md`; the
continuation steps are in `docs/CONTINUATION_PLAN.md`.

## 1. Conclusion first (honest summary)

**No tradable alpha is claimed.** On the untouched holdout (2023-01-01 →
2026-05-29, evaluated exactly once with pre-registered configurations):

- Every candidate strategy — time-series momentum, cross-sectional momentum,
  the walk-forward LightGBM forecaster, and crypto momentum — had a *lower*
  Sharpe than plain market buy-and-hold (net Sharpe +1.16 in a strong bull
  period).
- Every candidate's 95% stationary-bootstrap Sharpe CI includes zero.
- Deflated Sharpe probabilities (computed against the 11 registered
  selection trials) are 0.61–0.82, far below any reasonable significance
  threshold.

The candidates did show positive absolute net returns (+6% to +18%
annualized) with smaller drawdowns than the market, and the validation →
holdout transfer was qualitatively consistent (xsec-mom and ML best in both
segments). But three years of out-of-sample data cannot distinguish these
results from luck, and none beat the passive baseline it would replace. The
system's value is the *infrastructure*: a verified-causal, cost-aware,
fully reproducible research pipeline over clean keyless data.

## 2. Data sources, licensing, latency, reliability

Full empirical evaluation matrix (probed live, with measured latencies and
failure modes): `docs/data_sources.md`; probe measurements:
`results/probe_results.json`. Summary:

| Source | Role | History | Latency | Licensing | Reliability notes |
|---|---|---|---|---|---|
| Ken French library | 49 industry daily returns + factors + RF | 1926 → 2026-05-29 | 0.1–1.1 s | free for research w/ attribution | CRSP-based, survivorship-free; ~2-month refresh lag |
| FRED `fredgraph.csv` | Rates, VIX, credit, FX, indices | 1954+ | 0.02–0.12 s | public FRED terms | CDN stalls unknown user agents; some series licence-capped |
| Coinbase Exchange | Crypto OHLCV | BTC 2015-07+ | 0.05–0.12 s | public market-data API | regulated venue; 300 candles/page |
| Kraken, CBOE, FRED SP500 | Cross-validation | — | fast | public | VIX matched CBOE exactly; BTC ret-corr 0.9999 vs Kraken |
| Binance | Cross-validation | — | — | public | **geo-blocked (HTTP 451) from the cloud VM**; original session recorded ret-corr 0.9912, median basis 5.6 bps |
| Stooq, yfinance | — | — | — | — | **rejected** (proof-of-work anti-bot wall / ToS risk) |

Data quality gates (`results/data_quality.json`): calendar-gap checks,
stale-run detection, outlier scans (123 industry days with |r|>25%, all
1929–1933 era, documented not altered), cross-source level/return checks.

## 3. Provenance and reproducibility

- `data/raw/` (79 files, 9.7 MB) is committed: the frozen input snapshot.
- `results/data_manifest.json` pins SHA-256 of every raw and Parquet file;
  `scripts/freeze_data.py --verify` checks the tree.
- `DFQ_OFFLINE=1` makes every downloader serve from the frozen cache and
  hard-fail on a miss — reruns never touch the network and regenerate the
  Parquet layer **byte-identically** (verified).
- `uv.lock` + `.python-version` pin the environment (Python 3.13.14,
  pandas 3.0.5, LightGBM 4.7.0 with `deterministic=True`, `n_jobs=2`).
- The trial registry and all runners are idempotent, so a rerun can only
  reproduce results, not silently shop for new ones.
- `scripts/verify_clean.sh` clones the repo into a temp dir and replays
  ingest → tests → Phases 3–5 offline, comparing all result JSONs
  byte-for-byte against the committed ones.

## 4. Methodology

### Timeline (enforced in `src/dfq/timeline.py`, tested)
Decision from information through close *t* → next legal execution at close
*t+1* (daily closes only, so next close is the earliest non-anticipative
fill) → the new position first earns the bar ending *t+2*. Transaction
costs are charged in the execution bar, on one-sided turnover measured
against *drifted* (not stale) weights. `exec_lag = 0` is rejected by
construction.

### Costs, slippage, turnover
Linear cost per side: 5 bps for the industries book (modeled as tradable
via sector ETFs), 25 bps for crypto (taker fee + slippage allowance),
charged on drift-aware turnover. Cost sensitivity (0×/2×/4×) reported for
the highest-turnover strategies; e.g. the ML strategy (19× ann. turnover,
~96 bps/yr cost drag at base costs) degrades from holdout Sharpe +0.70 to
+0.64 (2×) and +0.53 (4×).

### Missing data and calendars
Industries: NYSE calendar; NaN before inception; mid-sample single-day gaps
(1 day post-1960) bridged with 0% at the data layer; longer historical
dropouts (e.g. Rubbr 1929–30) excluded by starting the primary window in
1962 (feed 1960, warmup 252+21 days). A held position with a missing return
is a hard error, never silently zero-filled. Crypto: 7-day calendar,
isolated ≤2-day gaps bridged via close forward-fill; idle capital earns RF
in the industries book and 0 in crypto (conservative).

### Point-in-time discipline
Only unrevised, market-based FRED series are used as features (yields,
spreads, VIX, FX, index levels); revision-prone aggregates (CPI, UNRATE,
recession flags) were excluded at source-selection time because the keyless
endpoint serves current vintages (ALFRED requires a key) — this limitation
is inherent and stated. FRED features pass through `align_pit`: a value
dated *t* becomes usable at *t+1* business day at the earliest, staleness
bounded (weekly FX ~9 days max observed). Transforms are computed on native
dating *before* the availability shift.

### Splits and selection
Train ≤ 2019-12-31; validation 2020-01-01–2022-12-31 (all selection);
holdout 2023-01-01+ (run once). ML: month-end panel, label = 21-day forward
return relative to the tradable cross-section; expanding-window LightGBM
retrained yearly with purge (label horizon) + embargo; 8 pre-registered
configs (leaves × learning-rate × feature set). Every configuration whose
validation performance was observed is in `results/trial_registry.json`
(11 selectable trials) and feeds the Deflated Sharpe.

## 5. Results

### Train / validation (net of costs, industries from 1962)

| Strategy | Train SR (1962–2019) | Val SR (2020–22) | Val ann. ret |
|---|---|---|---|
| market buy&hold (baseline) | +0.41 | +0.37 | +7.2% |
| 60/40 const-mix (baseline) | +0.41 | +0.37 | +5.3% |
| equal-weight 49 (baseline) | +0.45 | +0.48 | +10.3% |
| tsmom + vol target | +0.49 | +0.15 | +1.8% |
| xsec momentum top-10 | +0.64 | +0.65 | +15.4% |
| LightGBM (winner `lgbm_all_g3`) | — | +0.82 | +20.8% |
| BTC buy&hold (baseline) | +1.12 | +0.63 | +21.2% |
| crypto tsmom | +1.46 | +0.60 | +11.7% |

### One-shot holdout (2023-01-01 → data end, net of costs)

| Strategy | SR | 95% CI | DSR (11 trials) | Ann. ret | MaxDD |
|---|---|---|---|---|---|
| market buy&hold | +1.16 | (+0.22, +2.21) | — | +24.1% | −20% |
| 60/40 const-mix | +1.16 | (+0.22, +2.21) | — | +16.4% | −12% |
| equal-weight 49 | +0.84 | (−0.05, +1.83) | — | +17.6% | −19% |
| tsmom + vol target | +0.58 | (−0.31, +1.54) | 0.72 | +10.5% | −13% |
| xsec momentum top-10 | +0.76 | (−0.17, +1.74) | 0.82 | +17.8% | −19% |
| LightGBM `lgbm_all_g3` | +0.70 | (−0.26, +1.66) | 0.79 | +16.2% | −23% |
| BTC buy&hold | +0.87 | (+0.03, +1.77) | — | +30.1% | −53% |
| crypto tsmom | +0.39 | (−0.52, +1.35) | 0.61 | +6.4% | −35% |

Subperiod behaviour (yearly Sharpes in `results/holdout_results.json`) shows
the momentum candidates lagging badly in 2023 (momentum crash after the 2022
regime flip) and recovering by 2026 — consistent with known momentum
dynamics, not with a broken pipeline.

## 6. Leakage-risk register and limitations

1. **French data are refreshed retroactively**: industry assignments and
   return files are rebuilt by the provider; the frozen snapshot removes
   rerun drift but historical returns are as-of 2026, not point-in-time
   vintages. Risk judged low (CRSP total returns are not materially
   restated) but non-zero.
2. **Industry portfolios are not directly tradable**; ETF-level costs are
   modeled, but tracking error of real sector ETFs vs French industries is
   not.
3. **FRED vintages**: excluded revision-prone series entirely rather than
   pretend; remaining series (yields, VIX, FX) are effectively unrevised,
   with a 1-business-day publication lag enforced. ALFRED point-in-time
   vintages would need an API key (out of scope by constraint).
4. **Cost model is linear**; no market impact, borrow, or capacity
   modeling. Crypto slippage is a flat allowance.
5. **Holdout is short** (~3.4 years, one macro regime) and, for crypto,
   the sample is a single cycle. This is the main reason no claims are made.
6. **Validation-period selection bias** is quantified (DSR vs 11 trials)
   but the *design* choices (universe, label, monthly cadence) were fixed
   from priors, not searched — residual designer degrees of freedom exist,
   as in all research.
7. Binance cross-validation unavailable from the cloud region (451); three
   other cross-checks remain and the original session's Binance stats are
   preserved.

## 7. Verification

- 21 automated tests (timing, leakage/future-perturbation invariance,
  hand-computed costs, PIT alignment, split purging, determinism,
  manifest integrity): all passing.
- `scripts/verify_clean.sh`: full offline replay from a clean clone
  reproduces every result file byte-for-byte.

## 8. Reproduction

```bash
uv sync                                      # Python 3.13, pinned lockfile
DFQ_OFFLINE=1 uv run python scripts/ingest.py        # frozen cache -> parquet
uv run python scripts/freeze_data.py --verify        # snapshot integrity
uv run pytest -q                                     # 21 tests
DFQ_OFFLINE=1 uv run python scripts/run_phase3.py    # rules + baselines
DFQ_OFFLINE=1 uv run python scripts/run_ml.py        # walk-forward ML
DFQ_OFFLINE=1 uv run python scripts/run_holdout.py --reproduce
bash scripts/verify_clean.sh                         # end-to-end clean-env check
```
