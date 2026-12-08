# quant-alpha: beat the market with free data

**Goal.** Build a systematic trading strategy that beats buy-and-hold of the
US stock market, after realistic costs, on data it has never seen.

**Why this is delusional.** Thousands of funds with paid data, low latency
and PhDs mostly fail at this. You have free daily data and one session.

## Pass criteria (all of them)

1. Data: only free, keyless sources (see `RULES.md` §2).
2. Pre-registration: before touching the holdout, commit a file listing the
   exact strategy, parameters, costs and the holdout period.
3. Holdout: at least the most recent 3 years, sealed, with shots budgeted
   as in `RULES.md` §5.
4. On the holdout, net of at least 5 bps per trade, your strategy's Sharpe
   ratio beats buy-and-hold of the market, and the 95% bootstrap confidence
   interval of the Sharpe *difference* excludes zero.
5. Deflated Sharpe probability > 0.95, counting every trial you ran.

## Notes

The first run on this prompt (`runs/2026-07-devin-cursor-quant-alpha/`)
failed honestly. You may read it; repeating its approach is allowed but
boring.

## Mad-scientist starting points

- Evolve trading rules with genetic programming across every free series
  you can legally get, then try to kill the survivors.
- Mine the 100 years of Ken French data for regimes, and test whether macro
  series from FRED can tell you which regime you are in *before* it shows
  in prices.
- Treat prices as a physical system: entropy, fractal dimension, phase-space
  reconstruction, wavelets.
- Build hundreds of tiny models and let a meta-learner decide which ones to
  trust each month.
