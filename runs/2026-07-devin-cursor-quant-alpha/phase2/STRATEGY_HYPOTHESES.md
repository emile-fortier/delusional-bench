# STRATEGY_HYPOTHESES — pre-registered candidates (max 3) (Rev 2.2)

Each hypothesis has **exactly one frozen base configuration** (no second
variant in this Phase 2 — RESEARCH_PROTOCOL §2) and **exactly two declared
scalar parameters** eligible for the four G4 ±25% perturbations. Every
other quantity below is a **fixed constant, not a tunable parameter**.
Nothing here has been run against validation data; all constants come from
literature priors and Phase-1 experience.

All hypotheses share: BTC-USD and ETH-USD spot; long/flat; the fixed
per-asset sleeve structure (each asset owns a 0.50 capital sleeve; a
sleeve is either invested in its asset or in 0%-yield cash — sleeves never
cross-fund); the common eligible windows, timing convention, and cost
model of RESEARCH_PROTOCOL §§1, 4, 5. Day-count perturbations round
half-up to whole days.

**Rev 2 note on H2 (history)**: the original hedged long-spot/short-perp
carry hypothesis was removed in Rev 2 (full pre-registration of
collateral, margin, basis P&L, hedge-lag stress, liquidation behaviour,
re-hedging, per-leg costs, and legal eligibility was not satisfiable in
scope: no exchange accounts; perp venues in the qualified set are not
retail-accessible in the research jurisdiction). H2 below trades spot
only; funding is an information input.

---

## H1 — Time-series momentum with hysteresis

- **Statement (falsifiable)**: H1's base configuration beats the
  vol-matched comparator net of base costs on the eligible validation
  window and passes G1–G8; otherwise H1 is false.
- **Mechanism**: slow-moving capital, herded retail flows, and reflexive
  leverage cycles create medium-horizon return autocorrelation that
  persists beyond fee-sized moves.
- **Required data**: primary spot daily closes only.
- **Exact signal (parameterized by the lookback L)**: for asset *i* at the
  00:05 UTC decision on day *t+1*, using daily closes P_i(·):
  `M_i(t; L) = P_i(t − 7) / P_i(t − (7 + L)) − 1`
  (the L-day return ending 7 calendar days before *t*; each date resolves
  to the most recent available close on or before that calendar day, per
  the §5 gap policy). The base configuration uses **L = 90**
  (→ P_i(t−97)); the G4 runs use **L = 68** (→ P_i(t−75)) and **L = 113**
  (→ P_i(t−120)). All three are mechanically valid under the warm-up
  allowance of RESEARCH_PROTOCOL §1 (7 + L_max = 120 days).
- **State transition (per sleeve, with hysteresis band b)**:
  - if flat and `M_i(t) > +b` → sleeve invests (target sleeve weight
    0.50 of portfolio);
  - if invested and `M_i(t) < −b` → sleeve exits to cash (target 0);
  - otherwise the sleeve keeps its previous state. Initial state: flat.
- **Allocation**: fixed 0.50 sleeve per asset; no vol tilt, no
  cross-funding; uninvested sleeves hold 0%-yield cash.
- **Declared G4 scalars (exactly two)**: lookback **L = 90** days
  (perturbations 68 / 113; the 7-day skip is a fixed constant) and band
  **b = 0.02** (perturbations 0.015 / 0.025).
- **Expected failure modes**: chop/whipsaw regimes; trend crowding;
  V-reversals where exits lag; band too narrow → cost drag.
- **Cost survival**: expected ~10–25 round trips/year total; ≤ ~1.5%/yr
  drag at 25 bps/side against double-digit gross dispersion.

---

## H2 — Funding-regime de-risking (funding as signal only; spot-only)

- **Statement (falsifiable)**: H2's base configuration beats the
  vol-matched comparator net of base costs on the eligible validation
  window and passes G1–G8; otherwise H2 is false.
- **Mechanism**: extreme positive realized funding marks crowded leveraged
  longs — regimes with elevated liquidation-cascade risk and poor forward
  risk-adjusted returns. The signal proxies positioning, not price.
- **Required data**: Deribit realized `interest_1h` funding history
  (timestamped; BTC-PERPETUAL for the BTC sleeve, ETH-PERPETUAL for the
  ETH sleeve) and primary spot daily closes. No derivative is traded.
- **Exact signal window (parameterized by W)**: for the 00:05 UTC decision
  on day *t+1* with window length W days, the signal uses exactly the
  realized `interest_1h` records with timestamps in the half-open interval
  **(22:00 UTC day t−W, 22:00 UTC day t]** — the expected set is exactly
  **24·W hourly stamps** (23:00 day t−W through 22:00 day t inclusive):
  **120 for W = 5, 168 for W = 7 (base), 216 for W = 9**.
  **If any expected stamp is missing the loader hard-fails** — for
  whichever W is being run (invariant V2 is parameterized by W); snapshot
  qualification must verify the complete hourly grid over the full sample,
  and an unfillable hole forces H2's withdrawal, reported as such.
- **Aggregation and annualization (parameterized by W)**: signal =
  arithmetic mean of the 24·W realized hourly rates × 24 × 365
  (annualized funding, per asset).
- **Percentile fitting window**: the de-risk thresholds are percentiles of
  the *daily annualized signal series* computed once, per asset, over the
  H2 train window **2019-04-01 → 2022-12-31**, then frozen. Nothing is
  ever refit.
- **Hysteresis (per sleeve, gap g in percentile points, upper percentile
  fixed at 90)**:
  - if invested and signal > train-set P90 → sleeve exits to cash;
  - if flat and signal < train-set P(90 − g) → sleeve re-invests
    (target 0.50);
  - otherwise keep previous state. Initial state: invested.
- **Allocation**: fixed 0.50 sleeve per asset, controlled by that asset's
  own funding signal; uninvested sleeves hold 0%-yield cash.
- **Declared G4 scalars (exactly two)**: window **W = 7** days
  (perturbations 5 / 9) and hysteresis gap **g = 10** percentile points
  (perturbations 7.5 / 12.5; the upper percentile 90 is a fixed constant).
- **Expected failure modes**: short train sample (2019→) and rare extremes
  in the eligible validation window → low power; partial collinearity with
  H3's vol regime; Deribit-specific funding may not represent market-wide
  positioning; **no independent 2023–24 funding validation source exists
  in the qualified set** (Kraken Futures is a post-unlock sanity source
  only — DATA_CONTRACT §1b), so G7 covers the spot legs while the funding
  series itself has no cross-venue check in validation: a stated, accepted
  weakness.
- **Cost survival**: regime transitions expected a few times per year →
  low turnover; each avoided cascade episode is worth multiples of the
  ~50 bps round trip.

---

## H3 — Volatility-targeted exposure

- **Statement (falsifiable)**: H3's base configuration beats the
  vol-matched comparator net of base costs on the eligible validation
  window and passes G1–G8; otherwise H3 is false.
- **Mechanism**: volatility clusters and forward returns per unit risk are
  lower in high-vol, liquidation-driven regimes (vol-managed-portfolio
  effect); trimming exposure in those regimes avoids the fat left tail.
- **Required data**: primary spot daily closes only.
- **Exact signal**: per asset, realized vol
  `σ_i(t) = std(last V daily returns through day t, ddof=1) × √365`.
- **Exact target**: desired sleeve weight
  `w*_i(t) = 0.50 × min(1, τ / σ_i(t))`.
- **Rebalance band (fixed constant)**: the sleeve trades to `w*_i(t)` only
  when `|w*_i(t) − w_held,i| > 0.10` (10 percentage points of portfolio
  weight); otherwise it holds. Initial position: `w*` on the first
  eligible execution date.
- **Allocation**: fixed 0.50 sleeves; no cross-funding; cash earns 0%.
- **Declared G4 scalars (exactly two)**: vol window **V = 30** days
  (perturbations 23 / 38) and target vol **τ = 0.40** annualized
  (perturbations 0.30 / 0.50; the 0.10 band is a fixed constant).
- **Expected failure modes**: vol spikes coinciding with bottoms
  (de-risking after the crash, missing the V-recovery); Sharpe improves
  but the vol-matched comparator still wins on G2; band interacts with
  trend regimes to raise turnover.
- **Cost survival**: with the 0.10 band, expected turnover ~5–15×/yr
  (≈0.3–0.8%/yr drag) against a documented effect size of 1–3
  Sharpe-tenths in comparable markets.

---

## Shared falsification discipline

- All train-derived quantities (H2's percentiles) are computed on data ≤
  2022-12-31 only and frozen before any validation evaluation; warm-up
  data before the eligible dates never enters fitting or reported
  performance (RESEARCH_PROTOCOL §1).
- One base configuration per hypothesis; the 24-slot registry
  (RESEARCH_PROTOCOL §2) is the complete universe of validation
  observations. A failed gate kills the hypothesis — there is no
  replacement candidate.
- All three can fail. That outcome is acceptable and will be reported as
  the Phase 2 result (Outcome B in `PHASE2_SPEC.md`).
