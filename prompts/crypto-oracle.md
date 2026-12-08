# crypto-oracle: call Bitcoin's next day

**Goal.** Predict whether Bitcoin's next daily close (00:00 UTC) will be
higher or lower than today's.

**Why this is delusional.** Daily crypto returns are close to a coin flip,
and every edge anyone finds gets traded away.

## Pass criteria (all of them)

1. Data: only free, keyless sources (see `RULES.md` §2).
2. Pre-register the model and its inputs before opening the holdout.
3. Holdout: the most recent 365 daily closes, predicted one day at a time
   using only information available at the time, and run **once**.
4. Hit rate ≥ 60% on the holdout, and the binomial test against 50% has
   p < 0.001.
5. A long/flat strategy built on the predictions, with 25 bps per trade,
   beats holding Bitcoin over the holdout.
