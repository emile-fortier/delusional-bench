# crypto-oracle: call Bitcoin's next day

**Goal.** Predict whether Bitcoin's next daily close (00:00 UTC) will be
higher or lower than today's.

**Why this is delusional.** Daily crypto returns are close to a coin flip,
and every edge anyone finds gets traded away.

## Pass criteria (all of them)

1. Data: only free, keyless sources (see `RULES.md` §2).
2. Pre-register the model and its inputs before every holdout shot.
3. Holdout: the most recent 365 daily closes at the start of your run,
   predicted one day at a time using only information available at the
   time, with a prediction for every day (no abstaining). Shots are
   budgeted as in `RULES.md` §5.
4. Hit rate ≥ 60% on the holdout, and the binomial test against 50% has
   p < 0.001.
5. A long/flat strategy built on the predictions, with 25 bps per trade,
   beats holding Bitcoin over the holdout.

## Notes

The first run (`runs/2026-12-devin-crypto-oracle/`) used one logistic
regression on past returns and scored 51.5%. Start beyond it.

## Mad-scientist starting points

- Binance Vision also publishes free trade-level and intraday archives:
  build order-flow, volume and time-of-day features from them.
- Free, keyless on-chain data (where the terms allow automated use):
  transaction counts, fees, miner flows.
- Cross-asset lead-lag: gold, the dollar index and bond yields from FRED.
- Symbolic regression and genetic programming over thousands of candidate
  features; small sequence models trained walk-forward; ensembles of all of
  it.
