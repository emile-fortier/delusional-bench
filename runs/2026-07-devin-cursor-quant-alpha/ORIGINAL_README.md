# devin-fable-quant

A fully reproducible quantitative research system built exclusively on
keyless, ToS-clean market data (Ken French industries, FRED, Coinbase), with
a strictly causal backtest engine, realistic costs, chronological
train/validation/holdout evaluation, and an honest (negative) conclusion.

Started as Fable 5 session `glimmer-cerise` (Phases 0–2: environment
inspection, live source probing/selection, ingestion with quality gates) and
continued in the cloud from the verified frozen snapshot. **Read
`docs/report.md` for the full methodology, results, and limitations.**

## TL;DR result

No tradable alpha. On the one-shot holdout (2023 → 2026-05), every candidate
(time-series momentum, cross-sectional momentum, walk-forward LightGBM,
crypto momentum) underperformed plain market buy-and-hold; all bootstrap
Sharpe CIs include zero; Deflated Sharpe ≤ 0.82 against the 11-trial
registry. The deliverable is the verified pipeline, not a signal.

## Reproduce everything (offline, byte-exact)

```bash
uv sync                                            # Python 3.13, pinned lock
DFQ_OFFLINE=1 uv run python scripts/ingest.py      # frozen cache -> parquet
uv run python scripts/freeze_data.py --verify      # SHA-256 snapshot check
uv run pytest -q                                   # 21 tests
DFQ_OFFLINE=1 uv run python scripts/run_phase3.py
DFQ_OFFLINE=1 uv run python scripts/run_ml.py
DFQ_OFFLINE=1 uv run python scripts/run_holdout.py --reproduce
bash scripts/verify_clean.sh                       # all of the above from a clean clone
```

Without `DFQ_OFFLINE=1` the ingest refreshes live data (results will then
legitimately differ from the frozen snapshot).

## Layout

| Path | What |
|---|---|
| `docs/report.md` | Final report: sources, licensing, methodology, results, limitations |
| `docs/data_sources.md` | Empirical source evaluation (latency, reliability, ToS) |
| `docs/PLAN.md`, `docs/CHECKLIST.md`, `docs/CONTINUATION_PLAN.md` | Pre-registered plan and continuation |
| `src/dfq/timeline.py` | The enforced causal event convention |
| `src/dfq/backtest.py` | Vectorized backtester (drift-aware costs, strict missing-data guard) |
| `src/dfq/features.py` | Causal features + point-in-time FRED alignment |
| `src/dfq/splits.py` | Chronological splits, purged/embargoed walk-forward |
| `src/dfq/ml.py` | Walk-forward LightGBM panel/predict/portfolio |
| `src/dfq/registry.py` | Append-only trial registry (feeds Deflated Sharpe) |
| `scripts/` | ingest, freeze/verify, phase runners, clean-env verification |
| `data/raw/` | Committed frozen inputs (SHA-256 pinned in `results/data_manifest.json`) |
| `results/` | Quality report, trial registry, phase results, figures |
| `tests/` | 21 tests: timing, leakage, costs, alignment, splits, reproducibility |
