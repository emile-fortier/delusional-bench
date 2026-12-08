# Crypto-oracle attempt log

| Attempt | Ladder | Idea and rationale | Progress gate written before execution | Result |
| --- | --- | --- | --- | --- |
| 1 (inherited) | 1 · textbook | [Returns-only logistic regression](../2026-12-devin-crypto-oracle/PLAN.md). Recent returns may encode momentum or reversal. | Meet the original holdout criteria. | Shot 1: 188/365 (51.51%), one-sided p=0.30037; net strategy −47.27% vs holding −47.53%. [Original report](../2026-12-devin-crypto-oracle/REPORT.md). |
| 2 | 1 · textbook | Compare an expanding-window returns-only logistic baseline with the same fit using candle shape, volume and taker-buy imbalance. Buying pressure and trading activity may add information not present in closes. | On the three fixed 180-day development folds, the expanded model must improve pooled hit rate by at least 2 percentage points over returns-only, and beat it in at least two folds. Log the majority baseline and all models, including failures. | Development only: 267/540 majority, 270/540 returns-only, 273/540 expanded. Expanded beat returns-only in 2/3 folds but improved pooled accuracy by only +0.56 percentage points, so the progress gate failed. No shot. |

## Queue

1. **Literature (§4 rung 2):** Reproduce the volume-bucket construction of Easley, López de Prado, and O'Hara's VPIN as a feature using historical trades, with Andersen and Bondarenko's critiques as robustness checks. Compare against simple taker imbalance. Also look for a published Bitcoin next-day directional model with reproducible inputs to replicate directly.
2. **Exotic (§4 rung 3):** Search a bounded set of symbolic return/flow rules with complexity penalties and blocked, nested time splits. Compare against bagged shallow trees and a conservative ensemble; log the search space and variant counts.
3. **Reframe (§4 rung 4):** Forecast a conditional return distribution and derive an up/down prediction for every day; test whether volatility regimes explain changes in calibration without allowing abstention.
4. **Build tools (§4 rung 5):** Build an as-of-join and leakage auditor for daily, intraday, and cross-asset inputs, plus a reusable nested walk-forward search harness with a paired performance comparison.
5. **Refill candidate:** Compare volume-time and clock-time representations of intraday imbalance. Only consider external series after checking access terms, availability timestamps and reproducible archives.
