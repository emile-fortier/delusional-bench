# Plan — glimmer-cerise (Claude Fable 5 Max)

Approved plan from the frozen local session (node 168 / exit_plan_mode).

Build an isolated quant workspace at `devin-fable-quant/` (own git repo + uv venv,
Python 3.13, pinned deps, resource caps for a shared machine).

1. **Data research**: empirically probe keyless APIs — Stooq (ETF/equity daily),
   FRED `fredgraph.csv` (macro, leakage-aware lagging), Coinbase+Kraken (crypto) —
   measure latency/coverage/reliability, document licensing & alternatives in a
   data-sources evaluation matrix.
2. **Pipeline**: ingest selected sources to Parquet with quality gates and
   cross-source validation. (Design pivoted: Ken French 49 industries instead of
   Stooq ETFs after Stooq PoW block; see `docs/data_sources.md`.)
3. **Strategies**: causal feature library; baselines (market, 60/40, equal-weight),
   time-series momentum + vol targeting, cross-sectional momentum, LightGBM
   walk-forward forecaster (purged/embargoed), ensemble; long/flat with realistic
   costs (5 bps ETF/industry, 25 bps crypto) and next-bar execution.
4. **Evaluation**: train ≤2019, validate 2020–2022, untouched holdout 2023–2026
   run once; trial registry + Deflated Sharpe, bootstrap CIs, cost/subperiod
   sensitivity.
5. **Report**: full methodology, results vs baselines, limitations, reproducibility
   in `docs/report.md`.

## Resource caps
- `OMP_NUM_THREADS=2`, LightGBM `n_jobs=2`, no process pools > 4
- Resident data < ~1.5 GB; disk under `data/` < 2 GB
- Keyless sources only — do not register API keys
