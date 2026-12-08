# CHANGELOG_PHASE2A_REV2 — amendment mapping

> **Historical record of Rev 2.** Where later revisions changed rules,
> the later documents govern — in particular, the "≤ 2 variants per
> hypothesis" budget described below was replaced in Rev 2.2 by the
> canonical rule: **one frozen base configuration per hypothesis, eight
> fixed validation observations per hypothesis, no replacement or second
> variant** (`CHANGELOG_PHASE2A_REV2_2.md`).

Phase 2A Rev 1 was **NO-GO**. Rev 2 incorporates every required amendment
from the Cursor review (A1–A6) and the Codex gatekeeper audit (blocks
B1–B5) directly into the canonical documents — no side letter. Labels
follow the order of the amendment list transmitted with the NO-GO notice.
All changes are documentation-only: no Phase 2B implementation, no market
data fetched or committed, no strategy trials, no holdout access.

## Cursor review A1–A6

| Ref | Required amendment | Exact changes |
|---|---|---|
| **A1** | Replace all public/raw-snapshot redistribution claims with a per-venue rights matrix: API query, private retention, raw redistribution, derived-work redistribution | `DATA_CONTRACT.md` §2 (new rights matrix + binding consequences; "not addressed = prohibited" principle). Redistribution claims removed from the §1a/§1b/§1c evaluation tables (former "Licensing/Redistribution" columns replaced by pointer to §2). No rights are claimed beyond the cited venue terms. |
| **A2** | Default packaging must exclude raw payloads and detailed derived market-data artifacts; use a private snapshot manifest, hashes, fetch identity, terms/version, cut time, and private replay path | `DATA_CONTRACT.md` §5 rewritten (private `snapshots/<version>/` tree; `SNAPSHOT_MANIFEST.json` with SHA-256, byte sizes, cut time, fetch identity, per-venue terms versions; `SNAPSHOT_DIR` + `OFFLINE=1` private replay path; published-artifact whitelist). `PHASE2_SPEC.md` §4 new non-goal (no raw/bar-level redistribution). `RESEARCH_PROTOCOL.md` §8 (report obeys rights matrix) and §9 V4 (release scanner). `ENVIRONMENT.md` disk bullet ("committable to git" claim removed; private retention + scanner cost). |
| **A3** | Use one canonical availability/decision time: 00:05 UTC | `RESEARCH_PROTOCOL.md` §4 header + §4.1 (single 00:05 UTC anchor for all data types; the separate per-hour funding availability rule "h+1h05m" is removed). `DATA_CONTRACT.md` §4 ("one anchor only" wording). Enforced as invariant V6 (§9). |
| **A4** | Remove Kraken Futures as a 2023–24 H2 validation source; describe it only as a post-unlock recent/holdout-era sanity source | `DATA_CONTRACT.md` §1b verdict rewritten (post-unlock sanity only, cannot cover 2023–24) and §3 ("no independent 2023–24 funding validation source exists" stated as limitation). `RESEARCH_PROTOCOL.md` §3 (accessible only after holdout unlock, never informs selection). `STRATEGY_HYPOTHESES.md` H2 failure modes (limitation restated). `DECISION_MEMO.md` §Decision-2 and §Risks. |
| **A5** | Fully pre-register H2's collateral, margin, basis P&L, realized funding timing, failed-leg/one-day hedge-lag stress, leverage/liquidation, re-hedging, costs, legal eligibility — or remove/replace H2 | **H2 removed and replaced.** `STRATEGY_HYPOTHESES.md`: Rev-2 note documents the removal rationale (full pre-registration of the hedged structure not satisfiable in scope: no exchange accounts; perp venues not retail-accessible in the research jurisdiction); new H2 = funding-regime de-risking, spot-only long/flat, funding strictly as information. `PHASE2_SPEC.md` §2 (derivatives data as information only), §3 (position space spot long/flat only, hedged-structure exception deleted), §4 (new non-goal: no traded derivatives). `RESEARCH_PROTOCOL.md` §5 (35 bps perp-leg cost line removed — no derivative fee schedule modeled). |
| **A6** | Raise embargoes to at least 97 days for H1 and 30 days for H3 | `RESEARCH_PROTOCOL.md` §1 (new per-hypothesis embargo table: H1 ≥ 97 d, H2 ≥ 30 d, H3 ≥ 30 d; general rule embargo ≥ longest lookback; applied at both split boundaries; replaces the former flat 14-day embargo). `STRATEGY_HYPOTHESES.md`: explicit embargo line added to each hypothesis. |

## Codex gatekeeper audit B1–B5

| Ref | Required amendment | Exact changes |
|---|---|---|
| **B1** | Default funding cutoff to 22:00 UTC unless evidence that 23:00 realized funding is finalized by 00:05 | `DATA_CONTRACT.md` §4 (22:00 UTC default cutoff; no finalization evidence is claimed for 23:00; evidence rule + registry-logged change path defined). `RESEARCH_PROTOCOL.md` §4.1 (funding usable only with timestamps ≤ 22:00 UTC of day *t*). `STRATEGY_HYPOTHESES.md` H2 required-data paragraph. |
| **B2** | Add an engine-level prohibition on predicted/forward funding; require timestamped realized Deribit `interest_1h` only | `RESEARCH_PROTOCOL.md` §4.6 (engine-level rule) and §9 V2 (loader must reject payloads containing predicted/estimated/current/next funding fields; test obligation). `DATA_CONTRACT.md` §4 ("Realized funding only" paragraph; aggregates computed by us). `DATA_CONTRACT.md` §1b verdict ("realized `interest_1h` only"). `STRATEGY_HYPOTHESES.md` H2. |
| **B3** | Strengthen G7 with Sharpe-sign preservation plus the stricter absolute/relative difference condition | `RESEARCH_PROTOCOL.md` §7 G7 rewritten: (a) Sharpe sign preserved, and (b) annualized net-return difference must satisfy **both** the ≤ 10% relative and ≤ 2 pp absolute bounds (the stricter always binds). Replaces the former single "< 15% relative" condition. |
| **B4** | Cite accessible fee tiers supporting 25/35 bp base costs; make selection-affecting sensitivity runs count toward the 24-trial budget | `RESEARCH_PROTOCOL.md` §5 (Coinbase Advanced tier schedule cited, retrieved 2026-07-26: taker 0.25% at ≥ $50K/30-day, 0.40% at ≥ $10K, entry tiers up to 0.60–1.20%; 25 bps declared tier-conditional; ×2/×4 mapped to lower tiers; the 35 bp perp figure is gone with A5 since no derivative is traded). `RESEARCH_PROTOCOL.md` §2 (all selection-affecting runs, including G3–G8 sensitivity evaluations, count toward the 24-trial budget; only reporting-only reruns exempt). `PHASE2_SPEC.md` §5.4 (implementability claims tier-conditional). `DECISION_MEMO.md` §Risks. |
| **B5** | Make incomplete-candle rejection, restricted-data release scanning, and holdout masking explicit testable invariants | `RESEARCH_PROTOCOL.md` §9 (new invariant table V1–V7 with per-invariant test obligations: V1 incomplete-candle rejection via synthetic clock; V4 release scanner with decoy-file test; V3 holdout mask boundary + flag-confinement test; plus V2/V5/V6/V7 supporting the other amendments). §3 (masking labeled a testable invariant). `DATA_CONTRACT.md` §4 (V1 cross-reference), §5 (scanner cross-reference). `DECISION_MEMO.md` Phase 2B plan step 3 (V1–V7 are a gate for proceeding). |

## Not changed

Objective, domain (BTC/ETH spot long/flat), split boundaries (train ≤2022,
validation 2023–24, holdout 2025→snapshot, one-shot), baselines, gates
G1–G6/G8, the 2-variant-per-hypothesis rule, and the honest-negative-
result framing are unchanged from Rev 1.
