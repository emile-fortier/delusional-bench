# DECISION_MEMO — Phase 2A conclusion and Phase 2B plan (Rev 2.2)

Date: 2026-07-27 (Rev 2.2). Author: Fable 5 (sole lead implementer).
Rev 2 incorporated the Cursor review (A1–A6) and Codex audit
(`CHANGELOG_PHASE2A_REV2.md`); Rev 2.1 unified the 00:05 UTC clock and
cleaned packaging; Rev 2.2 resolves the remaining Codex blockers
(`CHANGELOG_PHASE2A_REV2_2.md`): private-snapshot exclusion from the
repository itself, a fail-closed allowlist release scanner with a
checksum-bound adjacent attestation, one common eligible evaluation
window (validation P&L 2023-04-09 → 2024-12-31, holdout P&L 2025-04-09 →
cut), an executable 24-slot trial budget (one frozen base configuration
per hypothesis, eight enumerated observations each), and fully
deterministic baseline and hypothesis specifications.

## Decision

Phase 2A (Rev 2) is complete. I recommend proceeding to Phase 2B with:

1. **Domain**: BTC-USD and ETH-USD spot only, long/flat, daily decisions at
   the canonical 00:05 UTC anchor, days-to-weeks holding
   (`PHASE2_SPEC.md`). **No derivative is traded**; perp funding is an
   information input only.
2. **Data**: Coinbase Exchange as primary spot; Bitstamp as independent
   validation venue; Deribit realized `interest_1h` funding as the only
   funding input (22:00 UTC cutoff). Kraken Futures is a **post-unlock
   recent/holdout-era sanity source only** — it cannot and does not serve
   as a 2023–24 validation source. All $0, all keyless, all empirically
   probed from this machine (`probes/probe_results.json`). Binance and
   Bybit are geo-blocked here; OKX rejected under the unclear-rights rule;
   Yahoo/scraping banned. Rights are claimed only per the per-venue matrix
   (`DATA_CONTRACT.md` §2): automated query and private retention where
   documented, **no raw redistribution, summary-statistics-only derived
   publication**.
3. **Hypotheses**: the three fully deterministic candidates in
   `STRATEGY_HYPOTHESES.md` — trend-with-hysteresis (H1), funding-regime
   de-risking with funding as signal only (H2, replacing the removed
   hedged-carry hypothesis), vol targeting (H3) — **exactly one frozen
   base configuration each**, exactly two declared G4 scalars each, and
   eight enumerated registry slots each (base, four G4 perturbations,
   G3 ×2-cost, G6 delay, G7 cross-venue) = **24 trials exactly**.
4. **Evaluation law**: `RESEARCH_PROTOCOL.md` — train data end 2022-12-31
   and one common eligible window for all hypotheses and baselines
   (validation signals from 00:05 UTC 2023-04-08, P&L 2023-04-09 →
   2024-12-31; holdout signals from 00:05 UTC 2025-04-08, P&L 2025-04-09
   → cut, read once behind a testable loader mask), availability-lagged
   timing with next-close execution, tier-conditional 25 bps/side base
   costs with ×2 gate stress (×4 reporting-only), gates G1–G8 (G7 with
   sign-preservation plus dual absolute/relative bounds), fully
   deterministic baselines (§6, incl. the post-evaluation vol-matched
   comparator formula), and the eight testable invariants V1–V8
   (incomplete-candle rejection, realized-funding-only with H2
   completeness hard-fail, eligibility masking, fail-closed release
   scanning with adjacent attestation, execution lag, availability
   anchor, determinism) implemented **before** any strategy code.

Honest prior: given Phase-1 experience (all momentum-family candidates
failed to beat passive baselines out of sample), the most likely outcome
is **Outcome B** (documented negative result). The protocol is designed so
that this outcome is cheap to reach and trustworthy to report.

## Key risks accepted

- H2's funding history starts ~2019 → low statistical power, and there is
  **no independent 2023–24 funding validation source** in the qualified
  set (stated in `STRATEGY_HYPOTHESES.md` and `DATA_CONTRACT.md` §3); the
  spot legs remain G7-checkable.
- Validation window (2023–24) contains one regime (recovery/bull); G5/G6
  mitigate but cannot remove single-regime risk — a reason the holdout
  verdict is final.
- Geo-blocks make venue redundancy thinner than ideal; mitigated by two
  independent spot venues plus a tertiary (Kraken/Bitfinex) in reserve.
- The 25 bps cost base is tier-conditional (≥ $50K/30-day Coinbase
  Advanced tier); entry-tier retail costs are covered only by the ×2/×4
  stresses, and implementability claims must carry that condition.

## Phase 2B implementation plan (after review of this document set)

1. **Ingest + snapshot** (first, alone): downloaders with verbatim raw
   caching into the **private** `snapshots/<version>/` tree, availability
   timestamps, pagination; incomplete-candle rejection at ingest (V1);
   quality gates (gaps, outliers, venue cross-checks with the §3
   acceptance thresholds); `SNAPSHOT_MANIFEST.json` freeze recording
   hashes, byte sizes, cut time, fetch identity, and per-venue terms
   versions; `OFFLINE=1` mode with `SNAPSHOT_DIR` private replay path;
   loader-level holdout mask (V3).
2. **Engine**: timeline module (00:05 UTC anchor → decision → next-close
   execution → P&L → costs on drifted turnover), realized-funding-only
   loader rule (V2), tested before any strategy exists.
3. **Tests** (gate for proceeding): the full invariant set V1–V8 of
   RESEARCH_PROTOCOL §9, including the release scanner (V4) with a decoy
   raw file, plus future-perturbation invariance and hand-computed cost
   cases.
4. **Baselines** (protocol §6) run and frozen before any hypothesis.
5. **Hypotheses**: implement H1, H3 (spot-only) then H2 (funding signal);
   **one frozen base configuration per hypothesis and eight fixed
   validation observations per hypothesis (24 total) — no replacement and
   no second variant**; gates G1–G8 evaluated on validation only.
6. **One-shot holdout** for surviving candidates (if any); Kraken Futures
   recent-window sanity check happens only after this unlock; then final
   report with the same honesty bar as Phase 1 (negative results reported
   with equal prominence).
7. **Verification + packaging**: clean-environment offline replay
   reproducing every result file byte-identically (with the private
   snapshot); release built by `tools/make_release.py` (clean Phase 2
   export → ZIP → SHA-256 → fail-closed scan of the finished ZIP →
   checksum-bound attestation adjacent to the ZIP).

Estimated scope: ingest+engine+tests are the bulk; hypotheses themselves
are each ≤ ~100 lines of rule logic by design.

## Requested review

Approve or amend: (a) the Rev 2.2 document set, (b) the 24-slot
enumerated budget with one frozen base configuration per hypothesis,
(c) the common eligible windows (validation P&L from 2023-04-09, holdout
P&L from 2025-04-09), (d) the tier-conditional cost schedule, (e) the
deterministic hypothesis and baseline specifications. Phase 2B starts
only after that review.
