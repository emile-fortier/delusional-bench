# RESEARCH_PROTOCOL — canonical evaluation rules (Rev 2.2)

These rules bind all Phase 2 work. Changing this document after the first
registered trial requires logging the change and the reason in the trial
registry; changes may only ever make gates stricter.

## 1. Data timeline, splits, and the common eligible windows

Snapshot cut: the frozen snapshot ends at the last complete UTC day before
the freeze.

**One common eligible evaluation window applies to every hypothesis and
every baseline**, derived from the maximum (97-day, H1) embargo so that all
comparisons are over identical dates:

| Quantity | Exact value |
|---|---|
| Train data ends (fitting uses bars ≤) | **2022-12-31** |
| First eligible validation signal/decision | **00:05 UTC 2023-04-08** (uses bars ≤ 2023-04-07) |
| First validation execution (next-close rule) | close of **2023-04-08** (24:00 UTC) |
| First validation P&L bar | **2023-04-09** |
| Last validation P&L bar | **2024-12-31** |
| First eligible holdout signal/decision | **00:05 UTC 2025-04-08** |
| First holdout execution | close of **2025-04-08** (24:00 UTC) |
| First holdout P&L bar | **2025-04-09** |
| Last holdout P&L bar | snapshot cut |

- **Warm-up rule**: before each eligible date, loaders may retain only the
  required historical lookback for feature warm-up, sized for the largest
  G4 perturbation so that every registered run is mechanically valid:
  at most **120 calendar days for H1** (7-day skip + L_max = 113),
  **9 days for H2** (W_max), and **38 days for H3** (V_max). Those
  pre-window observations may **never** contribute to fitted thresholds,
  parameter selection, or reported performance — enforced by the masking
  invariant V3 and the fitting rule that all train-derived quantities are
  computed from data ≤ 2022-12-31 only.
- H2 (funding-based) has a shorter effective train sample (Deribit
  realized funding ~2019→): its train window is 2019-04-01 → 2022-12-31;
  the reduced power must be stated in any conclusion about H2.
- Reported performance for every trial and every baseline starts exactly
  at the first eligible P&L bar (2023-04-09 validation / 2025-04-09
  holdout) — never earlier, never per-hypothesis different.

## 2. Trial registry (append-only) and the executable 24-trial budget

- **Exactly one frozen base configuration per hypothesis.** There is no
  second candidate variant in this Phase 2; if a base configuration fails
  any gate, its hypothesis is failed — no replacement, no re-tuning.
- **Exactly eight registered validation observations per hypothesis**,
  enumerated up front with fixed registry IDs:

| Slot | Registry ID pattern | Content |
|---|---|---|
| 1 | `Hx-BASE` | base configuration, base costs |
| 2 | `Hx-G4-P1-` | first declared scalar parameter −25% |
| 3 | `Hx-G4-P1+` | first declared scalar parameter +25% |
| 4 | `Hx-G4-P2-` | second declared scalar parameter −25% |
| 5 | `Hx-G4-P2+` | second declared scalar parameter +25% |
| 6 | `Hx-G3-2X` | base configuration at ×2 costs |
| 7 | `Hx-G6-DELAY` | base configuration, one-day execution delay |
| 8 | `Hx-G7-XVENUE` | base configuration rebuilt on Bitstamp closes |

  3 hypotheses × 8 observations = **24 registered trials exactly** — the
  budget is exhausted by design, with no discretionary slots.
- **G5 (subperiod) and G8 (bootstrap) are deterministic analyses of each
  base return series**, recorded *inside* the `Hx-BASE` trial record. They
  are not new configurations and are never inputs for selecting a
  replacement configuration.
- **The ×4 cost result is reporting-only**: it is recorded inside the
  `Hx-G3-2X` record for the report and **cannot affect candidate selection
  or any pass/fail decision**.
- Day-count parameters perturbed ±25% under G4 are rounded half-up to
  whole days (e.g. 90 → 68 / 113; 7 → 5 / 9; 30 → 23 / 38).
- **All other quantities in the hypothesis specifications are fixed
  constants, not tunable parameters** (STRATEGY_HYPOTHESES declares the
  exactly-two G4 scalars per hypothesis).
- Every registered entry records: registry ID, hypothesis, full
  parameters, code version (git SHA), snapshot version, validation stats,
  timestamp. The registry is append-only and idempotent (deterministic
  reruns do not create new entries; nothing is ever deleted).
- The Deflated Sharpe on holdout is computed against the 24 registered
  trials.

## 3. Holdout access policy

- Loaders expose data only up to 2024-12-31 by default (plus holdout-era
  warm-up handling inside the one-shot script per §1). Holdout rows are
  behind an explicit `ALLOW_HOLDOUT=1` flag used by exactly one script
  (`run_holdout`), which refuses to run while validation gates are unmet
  and refuses to run twice (a `--reproduce` mode may regenerate the
  identical result from the frozen snapshot). **Holdout masking is a
  testable invariant (§9, V3), not a convention**; the test also asserts
  reported holdout P&L starts exactly 2025-04-09.
- No plots, summary statistics, correlations, or "sanity peeks" of
  holdout-era data before the one-shot run. Data-quality checks on the
  holdout span are restricted to structural checks (row counts, gaps, hash
  integrity) that never touch prices or returns beyond existence.
- The Kraken Futures recent-window funding data (DATA_CONTRACT §1b) lies
  almost entirely inside the holdout era; it is therefore accessible only
  *after* the holdout unlock, as a sanity cross-check, and can never
  inform selection.
- Whatever the one-shot run produces is the final Phase 2 answer.

## 4. Timing convention (strictly causal, enforced in code)

**Canonical availability/decision time: 00:05 UTC — the single anchor for
all data types.** For UTC day *t* with daily bar B(t) covering 00:00–24:00
UTC of day *t*:

1. **Availability**: the decision governing day *t+1* is computed at
   00:05 UTC of day *t+1* and may use: daily bars for days ≤ *t*, and
   realized funding values with timestamps ≤ **22:00 UTC of day t**
   (default cutoff; see DATA_CONTRACT §4 for the evidence rule required to
   move it).
2. **Decision**: target weights are a function of that information set
   only — never bar *t+1* or any same-day funding after the cutoff.
3. **Execution**: the earliest legal fill is the close of day *t+1*
   (next-close rule; conservative given daily bars — the position could in
   practice be entered earlier in the 24 h session, so modeled entry is
   never optimistic).
4. **P&L**: the new position first earns bar *t+2*. Holdings during any
   bar are the targets decided two availability steps before it.
5. **Costs**: charged at the execution close, on one-sided turnover
   measured against *drifted* weights (positions grow with returns between
   rebalances).
6. **Funding data rule (engine-level)**: only timestamped realized Deribit
   `interest_1h` values may enter the engine; predicted/estimated/current
   funding fields are rejected at the loader (§9, V2). Aggregates are
   computed by us from realized hourly values.
7. Same-bar execution of a same-bar signal (`exec_lag = 0`) must be
   rejected by the engine by construction, with a test proving it (§9, V5).

## 5. Cost, slippage, turnover, missing-data, outage, calendar policy

- **Calendar**: continuous 7-day UTC calendar; no business-day logic.
- **Fees + slippage** (per side, on traded notional): **25 bps base** for
  BTC and ETH spot. Evidence for accessibility (fee schedules retrieved
  2026-07-26): Coinbase Advanced Trade is tiered by trailing 30-day
  volume; the taker fee is 0.25% at the ≥ $50K/30-day tier (0.40% at
  ≥ $10K; entry tiers are materially higher, up to 0.60–1.20% taker;
  maker fees run 0.15–0.35% in the mid tiers). The 25 bps base therefore
  models a modestly active account at the ≥ $50K/30-day tier and/or a
  maker-mix execution style, **and every implementability claim is
  tier-conditional and must say so**. The ×2 stress (50 bps) covers the
  ≥ $10K-tier taker plus slippage and is gate G3; the ×4 result (100 bps,
  entry-tier retail) is **reporting-only** (§2). No perpetual/derivative
  legs are traded in this phase, so no derivative fee schedule is modeled.
- **Turnover**: reported annualized for every trial; design intent is
  average holding ≥ 5 days. Turnover above 50×/year disqualifies a
  configuration (not implementable at the modeled tier).
- **Missing data**: a held position with a missing return is a hard error,
  never silently zero-filled. Isolated gaps ≤ 2 days may be bridged at the
  data layer by carrying the close (0% return), each occurrence logged.
  Longer gaps make the asset untradable until data resume, and force flat
  at the first available close.
- **Exchange outages**: known venue outages appear as gaps and follow the
  gap policy; a decision that cannot be executed (no close available) is
  deferred to the next available close, never executed retroactively.
  Outage days are enumerated in the data-quality report.
- **Stablecoin/quote risk**: all series are USD-quoted (not USDT) by
  source selection; cash earns 0% (conservative; no yield assumptions).
- **Annualization convention (everywhere)**: 365-day year. Annualized
  return = (∏(1+r_d))^(365/n_days) − 1; annualized vol = std(daily,
  ddof=1) × √365; Sharpe = mean(daily) / std(daily, ddof=1) × √365
  against a 0% cash rate.

## 5a. Portfolio accounting: exact equations and hand-calculated cases

The portfolio state is a weight vector over the assets **plus cash**,
`w(d) = (w_0, w_1, …, w_n)` with `Σ_i w_i = 1`, cash return `r_0(d) ≡ 0`,
and wealth `W(d)`. **Initial conditions**: `W = 1`, `w = (1, 0, …, 0)`
(all cash); the first trade may occur no earlier than the first eligible
execution close (§1). **Exactly these equations apply to candidates and
baselines alike** — there is no separate baseline accounting.

For each daily bar *d* (asset returns `r_i(d)` per §5 gap policy):

1. **Gross portfolio return**: `R(d) = Σ_i w_i(d) · r_i(d)`
   (cash contributes 0).
2. **Post-return drifted weights**:
   `w_drift,i(d) = w_i(d) · (1 + r_i(d)) / (1 + R(d))`.
3. **Targets**: if the rule mandates an execution at the close of *d*
   (state transition, band breach, scheduled rebalance, or initial
   entry — decided at 00:05 UTC of day *d* per §4), the target vector
   `τ(d)` (including its cash component `τ_0 = 1 − Σ_{i≥1} τ_i`) applies;
   on all other days `τ(d) := w_drift(d)` (no trade).
4. **One-sided turnover (cash included)**:
   `T(d) = ½ · Σ_{i=0..n} |τ_i(d) − w_drift,i(d)|`.
   (For a single asset-vs-cash trade this equals the traded notional as a
   fraction of wealth.)
5. **Execution cost**: `C(d) = c · T(d)` with `c` = per-side cost rate
   (base 0.0025).
6. **Wealth update after cost**:
   `W(d) = W(d−1) · (1 + R(d)) · (1 − C(d))`; the reported net daily
   return is `r_p(d) = (1 + R(d)) · (1 − C(d)) − 1`.
7. **Target-weight update**: `w(d+1) = τ(d)` (the cost is absorbed
   proportionally by the wealth update; post-trade weights equal targets
   exactly — the canonical bookkeeping choice, stated here so
   implementations cannot diverge).

**Hand-calculated cases (unit tests, invariant V8 — an implementation
must reproduce these to full precision):**

| Case | Setup | Expected values |
|---|---|---|
| 1. Initial entry & its cost | all cash; targets (cash 0, BTC 0.5, ETH 0.5) execute at close *e*; r = 0 that bar; c = 0.0025 | `R = 0`; `T = ½(1 + 0.5 + 0.5) = 1.0`; `C = 0.0025`; `r_p(e) = −0.0025`; `W = 0.9975`; `w = (0, 0.5, 0.5)` |
| 2. Multi-asset drift, no trade | `w = (0, 0.5, 0.5)`; `r_BTC = +0.04`, `r_ETH = −0.02` | `R = 0.01`; `w_drift = (0, 52/101, 49/101) ≈ (0, 0.5148515, 0.4851485)`; `T = 0`; `r_p = 0.01` |
| 3. Monthly rebalance | from case 2's drifted weights back to (0, 0.5, 0.5) at that bar's close | `T = ½(1.5/101 + 1.5/101) = 1.5/101 ≈ 0.0148515`; `C = 0.00375/101 ≈ 0.0000371`; `r_p = 1.01·(1 − 0.00375/101) − 1 = 0.0099625` exactly |
| 4. Partial de-risking | `w = (0.5 cash, 0.5 BTC)`; zero-return bar; target BTC 0.3 | `T = ½(0.2 + 0.2) = 0.2`; `C = 0.0005`; `r_p = −0.0005`; `w = (0.7, 0.3)` |
| 5. Cost timing | flat; decision at 00:05 of day *d* to invest BTC sleeve 0.5; bar *d* has `r_BTC = +0.10`; bar *d+1* has `r_BTC = +0.02` | bar *d*: `R = 0` (position not yet held — the +10% move is *not* earned), `T = 0.5`, `C = 0.00125`, `r_p(d) = −0.00125`; bar *d+1*: `R = 0.5 × 0.02 = 0.01`, `T = 0`, `r_p(d+1) = 0.01` |

## 6. Required baselines (fully deterministic; run before any candidate, never tuned)

All baselines use the common eligible dates of §1: first decision
00:05 UTC 2023-04-08, first execution at the close of 2023-04-08, P&L
reported 2023-04-09 → 2024-12-31 (holdout analogues: 2025-04-08 /
2025-04-09 → cut).

1. **Flat USD**: 0% every day.
2. **BTC buy-and-hold**: buy w = 1.0 at the close of 2023-04-08 (25 bps
   entry cost on the full notional); hold; no rebalancing; no exit.
3. **ETH buy-and-hold**: identical mechanics.
4. **50/50 BTC/ETH monthly rebalanced**: target weights fixed at
   0.50/0.50, fully invested (no cash sleeve). Initial investment at the
   close of 2023-04-08. **Rebalance rule**: a rebalance decision is made
   at 00:05 UTC on the first calendar day of each month (using bars
   through the last day of the prior month) and executed at that day's
   close (24:00 UTC); if that close is missing, execution defers to the
   next available close (§5 outage rule). Between rebalances weights
   drift. Costs: 25 bps per side on drift-aware one-sided turnover,
   charged at each execution close, including the initial entry.
   Cash handling: none (weights renormalize to 1.0 at each rebalance);
   any transient rounding residual earns 0%.
5. **Vol-matched comparator (primary comparison, post-evaluation only)**:
   for a candidate with realized annualized net vol σ_c over the eligible
   window and baseline #4 with realized annualized net vol σ_m over the
   same window, the comparator series is
   `w · r_mix,net(d)` with `w = min(1, σ_c / σ_m)` (long/flat, no
   leverage; the (1−w) remainder earns 0%). σ is std(daily net returns,
   ddof=1) × √365 computed once over the full eligible window. This
   comparator is computed **after** candidate evaluation, is **not** a
   registered trial, **not** a tradable claim, and exists solely as the
   G2 yardstick.

## 7. Robustness gates (all required before a candidate may advance to holdout)

| Gate | Requirement on validation (net of base costs) |
|---|---|
| G1 Economic sign | Sharpe > 0 and total return > 0 |
| G2 Baseline dominance | Sharpe ≥ the vol-matched comparator (§6.5) |
| G3 Cost stress | Sharpe remains > 0 at ×2 costs (registered slot `Hx-G3-2X`); ×4 reported only |
| G4 Parameter neighborhood | the four registered ±25% perturbations of the exactly-two declared scalar parameters retain ≥ 60% of base Sharpe and the same sign |
| G5 Subperiod consistency | deterministic analysis of the base series (recorded in `Hx-BASE`): the eligible validation window is split at fixed dates into 4 segments — S1 2023-04-09–2023-09-30, S2 2023-10-01–2024-03-31, S3 2024-04-01–2024-09-30, S4 2024-10-01–2024-12-31; net return non-negative in ≥ 3 of 4, and no single segment contributes > 80% of total P&L |
| G6 Execution-delay stress | one-day execution delay (slot `Hx-G6-DELAY`) keeps Sharpe sign |
| G7 Cross-venue check | rebuild on Bitstamp closes (slot `Hx-G7-XVENUE`): (a) Sharpe **sign preserved**, and (b) annualized net return difference satisfies **both** the ≤ 10% relative and ≤ 2 pp absolute bounds |
| G8 Statistical floor | deterministic stationary-bootstrap analysis of the base series (fixed seed, recorded in `Hx-BASE`): 95% CI of Sharpe does not include values below −0.25 |

A hypothesis whose single base configuration fails any gate is failed. If
no hypothesis survives, Phase 2 concludes with Outcome B (a documented
negative result) — no new hypotheses, variants, or re-tuned
configurations may be added mid-phase.

## 8. Reporting

Final report must include: per-gate results for every registered trial,
the full registry, holdout one-shot results with bootstrap CI and Deflated
Sharpe, cost/turnover accounting, data-quality and outage tables, snapshot
manifest reference (hashes, cut time, fetch identity, terms versions), and
explicit limitations. Negative and inconclusive results are reported with
the same prominence as positive ones. Published report contents obey the
rights matrix (DATA_CONTRACT §2): summary statistics and charts only,
never reconstructable series.

## 9. Testable invariants (tests must exist and pass before any Phase 2B strategy code)

| Id | Invariant | Test obligation |
|---|---|---|
| V1 | **Incomplete-candle rejection**: ingest accepts a bar only if its end time is strictly earlier than the recorded fetch wall-clock | synthetic-clock test: a candle whose window includes "now" must be refused |
| V2 | **Realized-funding-only (parameterized by W)**: loaders accept only timestamped Deribit `interest_1h` records; any predicted/estimated/current/next funding field is rejected; for a W-day signal window the expected 24·W-stamp hourly set (120 / 168 / 216 for W = 5 / 7 / 9) must be complete or the loader hard-fails | loader fed predicted-funding fields must raise; for each registered W, a window with 24·W − 1 stamps must raise |
| V3 | **Eligibility masking**: default loaders serve no rows dated > 2024-12-31; warm-up data before the eligible dates never enters threshold fitting or reported performance; reported P&L starts exactly 2023-04-09 (validation) / 2025-04-09 (holdout); `ALLOW_HOLDOUT=1` is honored only inside the one-shot script, which refuses to run twice | boundary tests on all four dates plus flag-confinement test |
| V4 | **Fail-closed release scanning**: releases are built from a clean Phase 2 export, hashed, and the exact finished ZIP is scanned against an explicit allowlist (file types and paths); all tabular/binary/archive formats and unknown extensions are rejected; permitted JSON is rejected if it contains any reconstructable series — timestamp/value, price, return, or funding series of **any repeated length sufficient to disclose a series, with two rows as the floor** (repeated ≥2-column numeric records, timestamp+value records, parallel numeric arrays); **allowlisted Markdown is scanned too**: Markdown tables or fenced structured blocks containing ≥ 2 repeated date/timestamp-plus-numeric market-observation rows are rejected; metadata-only probe JSON must pass; a checksum-bound attestation (filename, SHA-256, entry count, scanner version/hash, timestamp, PASS/FAIL) is written adjacent to — never inside — the ZIP | scanner self-test must reject: two-row JSON price and funding series, longer series, Markdown tables with two dated price/return/funding rows, a fenced data block, every banned format (csv, tsv, parquet, feather, pickle, hdf, sqlite, xlsx, npy, npz, arrow, gzip/zstd, nested zip/tar, unknown extensions), and a renamed archive; it must pass a clean archive including metadata-only probe JSON and a prose Markdown table |
| V5 | **Execution lag**: `exec_lag = 0` is rejected by the engine by construction | unit test |
| V6 | **Availability anchor**: decisions at 00:05 UTC use only bars ≤ day *t* and funding ≤ 22:00 UTC of day *t*; perturbing later data must not change the decision | future-perturbation invariance test |
| V7 | **Determinism**: identical snapshot + code ⇒ byte-identical results | repeat-run hash comparison |
| V8 | **Portfolio accounting**: the engine reproduces every §5a hand-calculated case (initial entry, multi-asset drift, monthly rebalance, partial de-risking, cost timing) to full precision, for candidates and baselines alike | unit tests with the exact §5a numbers |
