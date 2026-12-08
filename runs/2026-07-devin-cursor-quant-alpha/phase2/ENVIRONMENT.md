# ENVIRONMENT — machine inspection and method fit

Inspected 2026-07-26 (before any code beyond qualification probes).

## Machine

| Item | Value |
|---|---|
| CPU | Intel Xeon, 4 vCPU (1 thread/core) |
| RAM | 15 GiB (≈14 GiB available) |
| Disk | 252 GB overlay, ≈235 GB free |
| OS | Ubuntu 24.04.4 LTS, kernel 6.12 |
| GPU | none |
| Python | 3.13 via uv 0.11 (pinned lockfile); system 3.12 unused |
| Network | outbound HTTPS; **Binance (HTTP 451) and Bybit (HTTP 403) geo-blocked** — verified empirically, constrains the data contract |

## Why the proposed methods fit this machine

- **Data volume**: 2 assets × ~11 years daily spot (~8k rows/asset) plus
  ~7 years hourly funding (~61k rows/asset) ≈ a few MB in memory —
  thousands of times below RAM. Even hourly spot for robustness checks
  (~96k rows/asset) is trivial.
- **Compute**: the three hypotheses are closed-form/rule-based (rolling
  windows, thresholds); a full backtest over the sample is O(n) vectorized
  pandas — milliseconds to seconds on 4 vCPU. Bootstrap CIs (2k
  resamples) are the heaviest step at a few seconds. No GPU, no deep
  learning, no model ensembles are needed or planned (also a protocol
  non-goal).
- **Parallelism**: none required; everything single-process. Thread caps
  (`OMP_NUM_THREADS=2`) will be set anyway for polite coexistence.
- **Disk**: the frozen raw snapshot (JSON payloads for 2 venues + funding)
  is expected well under 100 MB. It is retained **privately** under
  `snapshots/<version>/` and excluded from all published packaging (rights
  matrix and private-snapshot policy, `DATA_CONTRACT.md` §2/§5); only the
  SHA-256 manifest is published. The release scanner (RESEARCH_PROTOCOL
  §9 V4) is a trivial additional workload for this machine.
- **Network reliability**: probe latencies 0.04–0.5 s and generous public
  rate limits mean full history ingest is minutes, done once, then frozen;
  offline mode removes the network from the research loop entirely.

Conclusion: the machine imposes no constraint on the chosen methods; the
binding constraints are data licensing/geo-availability (documented in
`DATA_CONTRACT.md`), not hardware.
