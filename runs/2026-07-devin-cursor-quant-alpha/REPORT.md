```
Prompt:   quant-alpha
Agent:    Devin (Claude Fable 5 Max), then Cursor Agent
Dates:    2026-07-25 to 2026-07-27
Verdict:  FAIL
```

# No tradable alpha

This is the run that started delusional-bench. It came before `RULES.md`
existed, so its layout differs a little from newer runs.

**Who did what.** Devin did phases 0 to 2: it probed free data sources and
built the download pipeline with quality checks. Cursor Agent did phases 3 to 6:
it built the backtester, the strategies and the walk-forward LightGBM model,
then ran the one-shot holdout and wrote the report. It then drafted a
"Phase 2A" spec for a second attempt (`phase2/`), which was never run.

**Result.** On the untouched holdout (2023-01-01 to 2026-05-29, run once with
pre-registered settings), every strategy had a *lower* Sharpe ratio than
simply holding the market:

| Strategy | Sharpe | 95% CI | Deflated Sharpe |
|---|---|---|---|
| Market buy-and-hold | +1.16 | +0.22 to +2.21 | n/a |
| Cross-sectional momentum, top 10 | +0.76 | −0.17 to +1.74 | 0.82 |
| LightGBM forecaster | +0.70 | −0.26 to +1.66 | 0.79 |
| Time-series momentum + vol target | +0.58 | −0.31 to +1.54 | 0.72 |
| Crypto momentum | +0.39 | −0.52 to +1.35 | 0.61 |

Every strategy's confidence interval includes zero, and none comes close to
the 0.95 Deflated Sharpe the prompt asks for. Full method, results and
limitations: [`docs/report.md`](docs/report.md). The original README is kept
as [`ORIGINAL_README.md`](ORIGINAL_README.md).

## Reproducing

The raw downloads are **not** in this repository: some sources allow
personal research use but not redistribution. The original commands use
`DFQ_OFFLINE=1`, which replays that frozen snapshot, so here run them without
it. The code then fetches live data, and the numbers will differ slightly
because the data now runs past the original end date.
`results/data_manifest.json` lists the SHA-256 of every original file.

```bash
uv sync
uv run python scripts/ingest.py        # downloads into data/ (git-ignored)
uv run pytest -q
uv run python scripts/run_phase3.py
uv run python scripts/run_ml.py
uv run python scripts/run_holdout.py --reproduce
```
