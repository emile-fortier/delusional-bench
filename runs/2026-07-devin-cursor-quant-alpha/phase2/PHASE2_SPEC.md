# PHASE2_SPEC — Phase 2 objective and scope (Rev 2)

Status: **Phase 2A (specification & data qualification), Revision 2
incorporating the Cursor review and Codex gatekeeper audit (see
`CHANGELOG_PHASE2A_REV2.md`). No strategy code may be written until this
document set is reviewed.**

## 1. Exact objective

Produce exactly one of the following, with evidence meeting the bar defined
in `RESEARCH_PROTOCOL.md`:

- **Outcome A**: one rigorously validated, practically implementable
  trading strategy on liquid crypto, using compliant free/low-cost data,
  that survives realistic costs, robustness gates, and a one-shot untouched
  holdout; **or**
- **Outcome B**: documented, reproducible evidence that none of the (at
  most three) pre-registered hypotheses survives realistic evaluation.

Outcome B is a full success of the research process. The mandate is *not*
to produce a positive backtest; it is to produce a trustworthy answer.

## 2. Initial market domain and instruments

- **Domain**: liquid crypto only.
- **Spot instruments**: BTC-USD and ETH-USD (the two deepest USD books;
  everything else is out of scope until these are exhausted).
- **Derivatives data as information only**: BTC and ETH perpetual-swap
  realized funding rates may be used as *signal inputs*. **No derivative
  is traded in this phase** — no perp legs, no hedged structures, no
  collateral or margin modeling (Rev 2; see STRATEGY_HYPOTHESES for the
  replacement of the original H2).
- Venue selection, data rights, and compliance are governed by
  `DATA_CONTRACT.md` (including the per-venue rights matrix and the
  private-snapshot packaging policy).

## 3. Target holding horizon and execution assumptions

- **Decision frequency**: once per day at **00:05 UTC** — the single
  canonical availability/decision anchor used everywhere (decision time,
  data availability, funding cutoff, and the V6 availability test all use
  this same convention; see `RESEARCH_PROTOCOL.md` §4 and
  `DATA_CONTRACT.md` §4).
- **Target holding period**: days to weeks (design intent ≥ 5 days average
  hold; hypotheses must include a turnover-control mechanism such as
  hysteresis bands or weekly rebalancing).
- **Execution model**: decisions formed from data available at 00:05 UTC
  are executed no earlier than the *next* daily close
  (conservative next-legal-execution rule; exact convention in
  `RESEARCH_PROTOCOL.md` §4). Fills at close price plus modeled costs; no
  intraday order-book simulation.
- **Position space**: long/flat on spot only (0 ≤ w ≤ 1 per asset,
  gross ≤ 1). No leverage, no shorts, no derivative legs of any kind.

## 4. Explicit non-goals

- No intraday/HFT signals, order-book microstructure, or latency-sensitive
  execution.
- No equities, FX, commodities, or macro overlays in this phase (revisit
  only if the data contract proves material benefit).
- No genetic programming, large model ensembles, deep learning, or
  unrestricted hyperparameter search; at most one interpretable model per
  hypothesis with a pre-registered, small parameter set.
- No live trading, no paper trading, no exchange accounts, no API keys with
  trading permissions.
- No traded derivatives: perpetuals, futures, options, or hedged
  spot/derivative structures (funding data is an information input only).
- No altcoin universes, DeFi yields, NFT/alt data.
- No data sources with unclear automated-access or redistribution rights
  (Yahoo Finance and all unofficial scraping are banned outright).
- No redistribution of raw market data or bar-level derived series in any
  published artifact (per the rights matrix in `DATA_CONTRACT.md` §2,
  enforced by the release scanner, RESEARCH_PROTOCOL §9 V4).

## 5. Success criteria (Outcome A)

A strategy may be *claimed* only if all of the following hold:

1. Passed every robustness gate in `RESEARCH_PROTOCOL.md` §7 on the
   common eligible validation window (P&L 2023-04-09 → 2024-12-31), before
   holdout access.
2. On the one-shot holdout (P&L 2025-04-09 → snapshot cut): net Sharpe
   > 0, net Sharpe ≥ the pre-registered primary baseline, and Deflated
   Sharpe ≥ 0.90 against the 24-trial registry.
3. Result reproduces byte-identically from the frozen data snapshot on a
   clean environment.
4. Implementable in practice: total modeled costs consistent with the
   cited, tier-conditional venue fee schedules (RESEARCH_PROTOCOL §5 —
   the 25 bps base assumes the ≥ $50K/30-day Coinbase Advanced tier, and
   any claim must state that condition); turnover and capacity
   sanity-checked.

## 6. Stop criteria

Research **stops with Outcome B** when any of these triggers:

- All three hypotheses fail the validation gates. Each hypothesis has
  **exactly one frozen base configuration** — no second variant, no
  replacement, no re-tuning; a single failed gate fails the hypothesis.
- The registry's **24 enumerated trial slots** (3 hypotheses × 8
  pre-declared observations, RESEARCH_PROTOCOL §2) are the complete
  universe of validation observations; there are no discretionary slots
  to spend.
- The winning validation candidate fails the holdout test (no second
  holdout access; the negative result is final for this phase).
- A data-contract violation (license, availability, integrity) removes the
  primary source and no qualified replacement exists.

Hard rule: the holdout is read exactly once, at the very end, per
`RESEARCH_PROTOCOL.md` §3. There is no iteration after holdout access.
