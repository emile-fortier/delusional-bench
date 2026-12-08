# Checklist — glimmer-cerise (Claude Fable 5 Max)

Status as of frozen tip (successful Phase-2 ingest).

- [x] Phase 0: Create isolated workspace, uv venv (py3.13), pinned deps, record machine specs
- [x] Phase 1: Empirically probe data sources; write `docs/data_sources.md`
- [x] Phase 2: Build ingestion pipeline (industries, factors, FRED, crypto) to Parquet + quality gates + cross-source validation
- [x] Phase 3: Feature library + backtester with costs/slippage + baseline & candidate strategies
- [x] Phase 4: Walk-forward ML (LightGBM), validation selection, trial registry, deflated Sharpe
- [x] Phase 5: One-shot holdout evaluation (2023+) of selected configs
- [x] Phase 6: Final report (`docs/report.md`) with results, charts, limitations

Completed in the cloud continuation (see `docs/CONTINUATION_PLAN.md`), plus:
- [x] Frozen raw-data snapshot committed with SHA-256 manifest + `DFQ_OFFLINE=1` mode
- [x] 21 automated tests (timing, leakage, costs, PIT alignment, splits, reproducibility)
- [x] Clean-environment byte-exact verification (`scripts/verify_clean.sh`)

## Resume note
Do **not** redo Phases 0–2. Start at Phase 3 using existing:
- `src/dfq/sources.py`, `scripts/ingest.py`
- `data/parquet/*.parquet`, `results/data_quality.json`
- `docs/data_sources.md`, `docs/environment.md`
