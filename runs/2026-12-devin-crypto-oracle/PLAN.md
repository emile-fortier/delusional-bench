# Preregistration: crypto-oracle

- Source: [Binance Vision](https://github.com/binance/binance-public-data), spot
  BTCUSDT 1-day klines (price in USDT, not USD). Use the monthly ZIPs for
  February 2025 through November 2026, and the daily ZIPs for December 1–7,
  2026. No other prices, pairs, datasets, accounts or keys. This non-commercial
  benchmark uses the public archives under the [Vision Dataset Terms](https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md).
  Binance Vision's archive host returned 404 for robots.txt; its own
  documentation expressly shows script downloads. Coinbase Exchange was
  dropped after its robots.txt returned 401. Bitstamp disallows API paths in
  robots.txt. Kraken's terms restrict automated extraction of its content, so
  its market-data endpoint was not used. No price payloads were retrieved in
  this source review; archive availability was checked with two HEAD requests.
- Cutoff: 2026-12-08 00:00 UTC, the last midnight before preregistration. The
  365 target closes are 2025-12-09 through 2026-12-08, inclusive, labeled at the
  right edge (e.g. Dec 7's candle closes at the Dec 8 boundary). Start with a
  fixed 301 pre-holdout candles, including the 2025-12-08 boundary close. Do
  not include candles outside these windows, use a partial day, backfill gaps,
  or move the cutoff in response to results.
- Single model: logistic regression. At prediction time use the four natural
  log close ratios over the preceding 1, 3, 7 and 30 days, all ending at the
  latest known close. Fit once on pre-holdout observations for which all
  features and the following close are available (270 training examples).
  Standardize each input with its training mean and population standard
  deviation (scale 1 if constant). Start all coefficients and intercept at
  zero. Run 1,000 full-batch gradient steps of size 0.1 on mean cross-entropy
  plus 0.05 times the sum of squared feature coefficients (intercept excluded).
  At a score of zero or greater, predict up; otherwise predict down. Actual
  flat is counted as not up. No tuning, alternate models, or refits.
- Walk forward once. Use the sequence of closes only through the previous
  candle to predict each target. Score at least 60% hits across all 365
  predictions and a one-sided exact binomial test against 50% with p < 0.001.
- Paper-only strategy: set exposure to 100% BTC for up and 0% for down.
  Forecasts are made after the prior candle closes; simulate fills at the
  target candle's open (first trade of the next interval; an idealized
  zero-latency fill). When held, mark wealth from that open to the following
  open or, on the final candle, to the final close. Start in cash, settle to
  cash at the final close, and deduct 25 bps on every buy and sell including
  entry and liquidation. Compare against buying at the first target candle's
  open and holding through the last close, **without** fees on the benchmark.
  The strategy must strictly beat that same-period benchmark.
- Before data download: commit this protocol, downloader, evaluator and
  synthetic tests. After committing, run tests on invented values, fetch the
  archive ZIPs without inspecting them, write their hashes, then run the
  evaluator once. The evaluator puts an exclusive one-shot marker in ignored
  `data/` before opening prices. Keep the same inputs, model and thresholds
  regardless of the result. No network retries on a blocked source.
