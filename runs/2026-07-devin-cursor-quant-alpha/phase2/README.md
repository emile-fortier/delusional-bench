# Phase 2 — trading research (clean Fable-led repository)

**Current status: Phase 2A Revision 2.3 — parameterized G4 perturbations
(H1 lookback formula, H2 24·W-stamp funding windows), canonical
one-base-configuration rule everywhere, exact portfolio/drift/turnover/
cost equations with hand-calculated unit cases (protocol §5a, invariant
V8), and a scanner hardened to the two-row reconstructable-series floor
with Markdown scanning; see `CHANGELOG_PHASE2A_REV2_3.md` (and the
earlier changelogs for prior revisions). Awaiting review. No strategy
code exists in this repository by design.**

This is a fresh, self-contained Phase 2 codebase. Lessons from Phase 1
(causal timing engine design, offline snapshot discipline, geo-block and
ToS findings, honest-negative-result reporting) inform the documents, but
no code, data, or results from any other model or prior repository are
merged here.

## Read in this order

| File | Contents |
|---|---|
| `PHASE2_SPEC.md` | Objective, domain/instruments, horizon, execution assumptions, non-goals, success & stop criteria |
| `DATA_CONTRACT.md` | Source qualification (probed empirically), licensing, latency, revision policy, costs, recommendations, snapshot/hash/offline policy |
| `RESEARCH_PROTOCOL.md` | Splits & holdout access policy, trial registry, timing convention, cost/missing-data/outage policy, baselines, robustness gates G1–G8 |
| `STRATEGY_HYPOTHESES.md` | The ≤3 pre-registered hypotheses (mechanism, data, failure modes, cost survival) — none selected or tuned |
| `CHANGELOG_PHASE2A_REV2.md` | Rev 2 amendment mapping (Cursor A1–A6, Codex B1–B5 → exact changed sections) |
| `CHANGELOG_PHASE2A_REV2_2.md` | Rev 2.2 Codex blocker mapping (snapshot exclusion, fail-closed scanner/attestation, eligible windows, 24-slot budget, deterministic specs) |
| `tools/release_scan.py`, `tools/make_release.py` | Fail-closed release scanner (with `--selftest`) and the build→hash→scan→attest packaging tool |
| `ENVIRONMENT.md` | Machine inspection and why the methods fit it |
| `DECISION_MEMO.md` | Phase 2A decision, accepted risks, Phase 2B implementation plan, review request |
| `tools/probe_sources.py` | The only code: data-source qualification probes (no strategy logic) |
| `probes/probe_results.json` | Raw probe measurements from this machine (2026-07-26) |

## Reproduce the probes

```bash
uv sync
uv run python tools/probe_sources.py
```

Note: reachability results are environment-specific (Binance/Bybit are
geo-blocked from this research VM; that is a documented finding, not a
transient error).
