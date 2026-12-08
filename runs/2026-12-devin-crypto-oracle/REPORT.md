Prompt:   crypto-oracle
Agent:    Devin (model name not exposed)
Dates:    2026-12-08 to 2026-12-08
Verdict:  FAIL

## What I tried

I froze [one logistic regression and its scoring protocol](PLAN.md) in
commit `235e497` before downloading any price data. The model fits on
270 pre-holdout examples and predicts up or down from the trailing 1-, 3-,
7-, and 30-day close returns. I tried no alternative variants or parameters.
The source was Binance Vision's free, keyless BTC/USDT daily spot archive.
I excluded Coinbase Exchange, Kraken and Bitstamp for the access and terms
reasons listed in the plan.

## What happened

I ran the frozen evaluator once. It made all 365 forecasts for the midnight
UTC closes from 2025-12-09 through 2026-12-08. Each forecast used only data
through the prior close; no holdout data went into model fitting.

| Metric | Result | Required |
| --- | ---: | ---: |
| Hit rate | 188/365 (51.51%) | ≥60% |
| Exact one-sided binomial p versus 50% | 0.3003699894 | <0.001 |
| Long/flat return, net of 25 bps per trade | −47.27% | Beat buy-and-hold |
| Same-period buy-and-hold return, without fees | −47.53% | Benchmark |

The model called up on 259 days, while BTC rose on 176; no day was flat.
The simulated strategy made 90 buys and sells combined and beat holding by
0.26 percentage points, but it still lost nearly half its starting value.
The hit rate and p-value both miss the thresholds, so the verdict is FAIL.
The slight outperformance does not establish a trading edge.

I verified hashes for all 29 archives, and the evaluator requires one valid
candle for every UTC day in the fixed window. Synthetic tests check the
archive window, prediction timing, fitting, fee accounting, and exact p-value.
The simulation assumes fills at the next candle's open with no latency,
spread, or slippage beyond the fee. Returns are measured in USDT, not USD.
Neither real trades nor live orders were placed.

## What I would try next

In a separate experiment, compare against a training-only majority-direction
baseline and reserve a new, untouched window to see whether close-return
features add predictive value. For a strategy comparison, model fill latency
and spread explicitly; the 0.26-point margin here is too small to ignore them.

## Reproduce from a fresh clone

With Python 3.10 or later and no third-party packages, run from the repository
root on this branch:

```sh
cd runs/2026-12-devin-crypto-oracle
python3 -m unittest -v
python3 run.py fetch
sha256sum -c SHA256SUMS
python3 run.py evaluate
```

Only evaluate if the hashes match: Binance Vision may revise an archive.
Keep the final command to one execution per checkout; the evaluator creates
an exclusive marker in ignored `data/` before reading the candles. The
downloaded data, one-shot marker, and detailed evaluation output remain
local in that directory.

Market data: [Binance Vision](https://data.binance.vision/). The reported
statistics derived from its dataset are attributed to Binance Vision and
shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
