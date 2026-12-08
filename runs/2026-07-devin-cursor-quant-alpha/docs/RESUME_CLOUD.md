# Cloud resume notes

This archive is a **slim** Fable-5 snapshot (no `data/raw` or `data/parquet`) so it
fits a 4 MB upload limit. Phases 0–2 code/docs/results are present; bulk market
data is not.

After extract:
1. `uv sync` (or recreate venv from `pyproject.toml` / `uv.lock`, Python 3.13)
2. Re-run Phase-2 ingest: `uv run python -u scripts/ingest.py`
3. Confirm `results/data_quality.json` refreshes, then continue Phase 3+

Do not redo source research (see `docs/data_sources.md`). Keyless sources only.
