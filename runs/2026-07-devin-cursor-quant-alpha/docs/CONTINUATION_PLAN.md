# Continuation Plan — resumed Fable 5 session (cloud)

Written after inspecting the frozen `glimmer-cerise` snapshot (archive SHA-256
`2e308d…706f`, verified). This continues the existing work; nothing from
Phases 0–2 is redone or replaced.

## What is actually in the frozen repository

- **Committed** (`9889a9c`): Phase 0–1 — environment snapshot
  (`docs/environment.md`), empirical source probes (`scripts/probe_sources.py`,
  `results/probe_results.json`), and the source-evaluation matrix
  (`docs/data_sources.md`) that selected Ken French 49 industries (primary
  equities), FRED unrevised market series (macro), Coinbase (crypto), with
  Binance/Kraken/CBOE/FRED-SP500 as cross-validation sources. Stooq and
  yfinance were rejected on ToS grounds; revised macro aggregates (CPI,
  UNRATE, USRECD) were excluded from features on point-in-time grounds.
- **Uncommitted** (Phase 2, complete and verified by `results/data_quality.json`):
  `src/dfq/sources.py` (cached keyless downloaders), `scripts/ingest.py`
  (Parquet ingest + quality gates + cross-source validation), plan/checklist
  docs. Bulk `data/` was omitted from the slim archive and must be re-ingested
  once, then frozen.

## Continuation steps

1. **Commit Phase 2 exactly as frozen** (separate commit, no edits), then graft
   the inner repo history onto the cloud repository branch so full provenance
   is preserved in the PR.
2. **Environment**: `uv sync` against the existing `uv.lock` (Python 3.13),
   `OMP_NUM_THREADS=2` honored everywhere.
3. **Re-ingest + freeze**: run `scripts/ingest.py` once (network), sanity-check
   `results/data_quality.json` against the frozen copy, then write a SHA-256
   manifest of `data/raw/` + `data/parquet/` and commit the raw cache so the
   submission reruns offline and byte-identically. Add an `DFQ_OFFLINE=1` mode
   (new commit, not a rewrite of Phase 2) that forbids network access.
4. **Phase 3 — causal engine**: a timeline module that makes the event order
   explicit and testable — information date `t` (close), next legal execution
   at close `t+1`, P&L accrual starting with the bar ending `t+2`, transaction
   costs charged on the execution bar, turnover measured against drifted
   weights. Feature library (industry momentum/vol; FRED features lagged one
   extra business day for publication). Baselines (market, 60/40 proxy,
   equal-weight), time-series momentum + vol targeting, cross-sectional
   momentum. Costs: 5 bps per side ETF/industry, 25 bps crypto (from the
   approved plan), plus cost-sensitivity sweeps.
5. **Phase 4 — ML**: LightGBM walk-forward (purged + embargoed, expanding
   window, `n_jobs=2`), chronological train ≤2019 / validation 2020–2022;
   every configuration evaluated on validation is recorded in a trial
   registry; selection happens on validation only; Deflated Sharpe computed
   against the registry size.
6. **Phase 5 — holdout**: 2023-01-01 → end of data (2026-05-29 for
   industries), run exactly once with the pre-registered configs; results
   reported as-is (negative/inconclusive included).
7. **Tests** (pytest): execution-lag alignment on synthetic impulses;
   no-lookahead invariance (perturbing future returns must not change today's
   position); cost/turnover arithmetic on hand-computed cases; split
   integrity (no overlap, embargo respected); FRED feature availability lag;
   end-to-end reproducibility (two runs → identical metrics hash).
8. **Phase 6 — report + archive**: `docs/report.md` (sources, licensing,
   latency, reliability, leakage risk, methodology, costs, results vs
   baselines, limitations incl. FRED vintage caveat and French tradability
   caveat, conclusion), exact reproduction instructions, and a final
   verification pass from a clean checkout running offline from the frozen
   cache.

## Constraints carried forward

Keyless sources only; `OMP_NUM_THREADS=2`; LightGBM `n_jobs=2`; resident data
< ~1.5 GB; all state inside this workspace; no anti-bot circumvention;
holdout touched once.
