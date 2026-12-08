# Environment Snapshot

Recorded at setup time (2026-07-26, America/Toronto).

## Hardware
| Item | Value |
|---|---|
| CPU | 12th Gen Intel Core i7-1260P (4P + 8E cores, 16 threads) |
| RAM | 16 GB total (~11 GB available at snapshot) |
| Disk | 475 GB (/home), 430 GB free |
| OS | Fedora Linux 44 (Workstation), kernel 7.1.4-204.fc44.x86_64 |

## Shared-machine constraints
This machine hosts ~10 concurrent agents working on the same task.
Load average spiked to >10 earlier in the day. Consequences for method choice:

- **Thread caps**: `OMP_NUM_THREADS=2`, LightGBM `n_jobs=2`, no process pools > 4.
- **Memory budget**: keep resident data < ~1.5 GB (daily-frequency data only).
- **Disk budget**: < 2 GB under `data/`.
- **No GPU** assumed usable; CPU-friendly models only (gradient boosting, linear
  models, closed-form stats). No deep nets.

## Software
| Item | Value |
|---|---|
| Python | 3.13.14 (uv-managed; system 3.14 avoided for wheel maturity) |
| Env manager | uv 0.11.32, project venv at `.venv/`, pinned via `uv.lock` |
| Key libs | numpy, pandas 3.0.5, pyarrow, scipy, scikit-learn, lightgbm 4.7.0, statsmodels, matplotlib, requests |

## Isolation
- Workspace: `devin-fable-quant/` in the agent's workspace (own git repo)
- No shared dotfiles, global config, or other agents' directories touched.
- All state (data, results, cache) lives inside this directory.
