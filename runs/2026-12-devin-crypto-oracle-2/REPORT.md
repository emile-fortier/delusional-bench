Prompt:   crypto-oracle
Agent:    Devin (model name not exposed)
Dates:    2026-12-08 to 2026-12-09
Attempts: 202
Shots:    1
Verdict:  FAIL

This campaign continues [the first run](../2026-12-devin-crypto-oracle/REPORT.md)
as attempt 1 and shot 1. The holdout stays fixed at the 365 midnight UTC closes
from 2025-12-09 through 2026-12-08; no moving windows. Shot 2 will require
one-sided exact binomial p < 0.00025 (0.001 / 2²), at least 60% accuracy
with one forecast per day, and a long/flat strategy with 25 bps per trade
that beats holding. Any future shot will be committed before it runs.
No new shot has been taken.

## Development results

Attempt 2 used only Binance Vision BTC/USDT daily spot candles ending on or
before 2025-12-08 00:00 UTC. I fit logistic models separately in each expanding
training window and predicted one day at a time in its next 180-day fold.
The reference model used 1-, 3-, 7-, and 30-day close returns. The expanded
model added the prior candle's intraday range, close location, open-to-close
return, volume relative to its previous 30 days, and one- and seven-day
taker-buy imbalances. A training-window majority predictor served as a
sanity check.

| Target close dates (UTC) | Majority hits | Returns-only hits | Expanded hits |
| --- | ---: | ---: | ---: |
| 2024-06-17 to 2024-12-13 | 87 | 92 | 82 |
| 2024-12-14 to 2025-06-11 | 88 | 93 | 103 |
| 2025-06-12 to 2025-12-08 | 92 | 85 | 88 |
| Total (540 predictions per model) | 267 (49.44%) | 270 (50.00%) | 273 (50.56%) |

The expanded model won two folds but gained only 0.56 percentage points
overall, below the prewritten two-point progress gate. These development
results are not evidence of holdout success. The three synthetic tests check
that archive ranges end before the holdout, future candles cannot change a
feature vector, and validation windows cover the expected dates without
overlap. The loader also rejects missing days, duplicates and out-of-window
candles. No orders were placed.

## Reproduce attempt 2

From the repository root, using Python 3.10 or later:

```sh
cd runs/2026-12-devin-crypto-oracle-2
python3 -m unittest -v
python3 dev.py fetch
sha256sum -c SHA256SUMS
python3 dev.py evaluate
```

Check all 66 hashes before evaluating; the publisher can revise its archives.
The downloader does not request holdout data. It uses the same free, keyless
archive source and access policy as attempt 1. Market data is from
[Binance Vision](https://data.binance.vision/) under its
[dataset terms](https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md).
Derived aggregate statistics are attributed to Binance Vision and shared
under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

## Comparable 365-day development window

Attempts 3 onward use the final 365 pre-holdout targets (2024-12-09 through
2025-12-08), scored on three expanding folds of 122, 122 and 121 days.
Accuracy, exact one-sided binomial p, and net paper returns are descriptive
on development data reused across attempts, not holdout evidence. Trades
cost 25 bps per entry or exit; fee-free buy-and-hold returned −9.45%.

| Attempt | Candidate | Hits | One-sided p | Net return |
| --- | --- | ---: | ---: | ---: |
| 3 reference | Daily logistic | 191/365 (52.33%) | 0.20117814 | −16.61% |
| 3 | Hourly order-flow + daily logistic | 174/365 (47.67%) | 0.82693903 | −34.13% |
| 4 | ETH and BNB cross-asset lead-lag | 189/365 (51.78%) | 0.26499499 | −27.34% |
| 5 | Coin Metrics on-chain activity + daily logistic | 176/365 (48.22%) | 0.76813397 | −32.99% |
| 6 | Recurrent echo-state reservoir | 177/365 (48.49%) | 0.73500501 | -31.76% |
| 7 | GP seed 11 | 174/365 (47.67%) | 0.82693903; adjusted 1.00000000 | -36.59% |
| 7 | GP seed 23 | 169/365 (46.30%) | 0.92867188; adjusted 1.00000000 | -23.61% |
| 7 | GP seed 47 | 174/365 (47.67%) | 0.82693903; adjusted 1.00000000 | -45.19% |
| 8 | Sweep best (retrospective) | 201/365 (55.07%) | 0.02968616; adjusted 1.00000000 | -16.78% |
| 8 | Sweep nested selection | 169/365 (46.30%) | 0.92867188; adjusted 1.00000000 | -32.23% |
| 9 | Equal-weight ensemble | 180/365 (49.32%) | 0.62323547 | -13.99% |
| 10 | Conditional return distribution | 188/365 (51.51%) | 0.30036999 | -11.26% |
| 11 | HAR-RV lagged variance + daily logistic | 187/365 (51.23%) | 0.33773235 | −23.23% |
| 12 | Volatility regime | 186/365 (50.96%) | 0.37676453 | -21.63% |
| 13 | Multi-horizon | 181/365 (49.59%) | 0.58290221 | -1.54% |
| 14 | Alignment at 16 UTC | 192/365 (52.60%) | 0.17306097; adjusted 0.34612194 | -11.83% |
| 14 | Alignment at 08 UTC | 180/365 (49.32%) | 0.62323547; adjusted 1.00000000 | -21.45% |
| 15 | Five-minute microstructure proxies | 182/365 (49.86%) | 0.54167762 | −23.12% |
| 16 reference | Daily logistic, shortened history | 178/365 (48.77%) | 0.69963001 | −29.79% |
| 16 | Six-pair breadth, median and dispersion | 190/365 (52.05%) | 0.23186603 | −12.16% |
| 17 | Engine retrospective best | 196/365 (53.70%) | 0.08673055; adjusted 1.0 | −9.13% |
| 17 | Engine nested selector | 165/365 (45.21%) | 0.97031384; adjusted 1.0 | −43.18% |
| 18 | Roll spread + daily | 182/365 (49.86%) | 0.54167762 | -21.30% |

The hourly model underperformed the daily reference. The archive had one
shortened BTC hourly bar and one missing hour. I
accepted the shortened close inside its existing UTC hour and filled the
empty hour with zero volume and the previous close, without using future data.

For attempt 3, run from the run folder after fetching and verifying daily
data above. The shared harness was run with NumPy 2.2.6, scikit-learn 1.7.2,
and one numerical-library thread:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 campaign.py fetch-hourly
sha256sum -c SHA256SUMS-hourly
python3 campaign.py orderflow
```

I excluded FRED because its [API needs a key](https://fred.stlouisfed.org/docs/api/api_key.html)
and its [terms' plain-language guidance](https://fred.stlouisfed.org/legal/)
says not to mine or scrape its data. ETH/BNB served as a permitted crypto
cross-asset test, not a macro substitute. It did not improve accuracy.
Reproduce attempt 4 with `python3 external.py fetch-cross`,
`sha256sum -c SHA256SUMS-cross`, and `python3 external.py cross`.

I used the [Coin Metrics Community API](https://coinmetrics.io/community-network-data/)
keylessly for non-commercial research. The model lags daily readings by
two days beyond the end of each observation interval, but the archive
does not establish their original publication timestamps or revisions.
The result was worse than the daily reference and does not justify a shot.
Reproduce attempt 5 with `python3 external.py fetch-chain`,
`sha256sum -c SHA256SUMS-chain`, and `python3 external.py chain`.

The three genetic-programming seed policies were corrected as one family;
the 400-rule sweep and one nested selection policy were corrected as a
401-member family. The highest observed development hit rate was the
retrospectively selected sweep rule: 201/365 (55.07%), Bonferroni p=1.0,
and −16.78% net versus −9.45% holding. Selection using only prior training days
yielded 169/365 (46.30%). The best prespecified accuracy remained the
daily reference at 191/365 (52.33%). The conditional distribution model
came closest to buy-and-hold in attempts 3–11, but still lagged it by
1.81 percentage points.

Reproduce attempts 6–10 with the corresponding subcommand:

```sh
python3 models.py sequence
python3 models.py gp
python3 models.py sweep
python3 models.py ensemble
python3 models.py distribution
```

The [sweep ledger](SWEEP.csv) logs all 400 individual rule results.

[Corsi's HAR-RV model](https://doi.org/10.1093/jjfinec/nbp001) reduced forecast
RMSE for realized variance by 16.39% against lag-one persistence, but
its lagged volatility features did not improve next-day direction.
After fetching and verifying the hourly data, reproduce with `python3 har.py`.

Reproduce attempt 12 with `python3 reframe.py regime`.

Reproduce attempt 13 with `python3 reframe.py horizons`.

Reproduce attempt 14 with `python3 reframe.py alignment`.

Attempt 15 audited quote volume and taker-buy volume against 42,758 actual
aggregate trades on 2024-10-15; seven complete five-minute bins agreed to
less than 0.000001% relative discrepancy. The daily features use five-minute
volume and order-flow proxies, not full trade ordering. The downloader uses
one bounded archive range for the audit; the loader fills 16 missing
five-minute intervals with the previous close and zero volume.
Reproduce with `python3 micro_breadth.py fetch-micro`,
`sha256sum -c SHA256SUMS-micro`, then `python3 micro_breadth.py micro`.

Six-pair breadth beat its shortened-history reference by 3.29 percentage
points, but did not beat buy-and-hold or reach the shot threshold.
After verifying ETH and BNB archives from attempt 4, reproduce with
`python3 micro_breadth.py fetch-breadth`, `sha256sum -c SHA256SUMS-breadth`,
and `python3 micro_breadth.py breadth`.

The nested search ran 2,048 configurations in 4.37 seconds on one thread.
It selected features, lag sets, transformations, ridge strengths and
targets entirely inside each outer fold's training history. Selection
did not generalize to the outer development folds. The retrospectively
highest-accuracy configuration barely beat holding, but its corrected
p-value was 1.0 and accuracy was 53.70%. Reproduce with
`python3 engine.py search` after verifying the daily, hourly and
five-minute archives. The [search ledger](ENGINE.csv) records every variant.

[Roll's spread estimator](https://doi.org/10.1111/j.1540-6261.1984.tb03897.x)
was real-valued on 65.49% of development dates under hourly sampling.
The spread features did not meet the directional progress gate.
After verifying the hourly archives, reproduce with `python3 roll.py`.

The paired development audit used 5,000 circular draws of 14-day blocks.
Against daily logistic, multiplicity-adjusted 95% intervals for accuracy
lift were [−9.04, +3.56] points (multi-horizon), [−3.84, +4.11] (16:00),
and [−13.70, −0.55] (nested search). No lower bound supported a positive
edge. Reproduce with `python3 engine.py audit` using the same data as the
search. This audit reuses development data and does not establish
performance on unseen dates.

**Shot decision:** The best raw development result remains the selected
400-rule sweep winner (55.07%, adjusted p=1.0). The strongest prespecified
accuracy in attempts 12–19 was 16:00 alignment at 52.60% (adjusted
p=0.34612). The multi-horizon policy beat holding by 7.91 percentage
points after fees but got only 49.59% of directions right. No candidate
met all three gates (60% accuracy, p < 0.00025, and net outperformance).
I did not spend shot 2 or open the fixed holdout. Only inherited shot 1
counts. Reused development results remain exploratory.

## Further development: expanding model and data diversity

The following attempts use the same 365 pre-holdout target dates.

| Attempt | Candidate | Hits | p (family-adjusted where applicable) | Net return |
| --- | --- | ---: | ---: | ---: |
| 20 | Nested tree selector | 180/365 (49.32%) | 1.00000000 | −39.72% |
| 20 | Best fixed tree by accuracy: histogram boost | 197/365 (53.97%) | 0.64195304 | −21.00% |
| 20 | Best fixed tree by net return: random forest | 192/365 (52.60%) | 1.00000000 | +2.95% |
| 21 | BTC-only matched | 176/365 (48.22%) | 0.76813397 | -26.63% |
| 21 | Pooled seven-asset transfer | 173/365 (47.40%) | 0.85242022 | -27.57% |
| 22 | Calendar-only | 176/365 (48.22%) | 1.00000000 | -39.76% |
| 22 | Calendar + daily | 186/365 (50.96%) | 0.75352906 | -23.13% |
| 23 reference | Matched daily logistic | 178/365 (48.77%) | 0.69963001 | −29.79% |
| 23 | Perpetual basis and settled funding | 176/365 (48.22%) | 0.76813397 | −28.63% |
| 24 | Spectral + permutation entropy | 187/365 (51.23%) | 0.67546469 | -21.69% |
| 24 | Haar wavelet energy | 180/365 (49.32%) | 1.00000000 | -29.70% |
| 25 | Filtered HMM mixture | 190/365 (52.05%) | 0.23186603 | -22.63% |
| 26 | Predictability router | 193/365 (52.88%) | 0.14757978 | -8.47% |
| 27 | Analog k=15 | 186/365 (50.96%) | 1.00000000 | -5.57% |
| 27 | Analog k=45 | 186/365 (50.96%) | 1.00000000 | -22.42% |
| 27 | Analog k=125 | 188/365 (51.51%) | 0.90110997 | -22.61% |

The 60-column feature union included revised on-chain archives without
as-published timestamps, so this experiment is exploratory. See
[ATTEMPTS.md](ATTEMPTS.md) for all eight fixed variants. Reproduce with
`python3 next_models.py trees` after verifying the existing archives.

Reproduce attempt 21 with `python3 next_models.py transfer`.

Reproduce attempt 22 with `python3 next_models.py calendar`.

Funding was observed on 700 of 707 development dates. The final seven
dates use a stale-value flag and the last known daily funding total,
because December's monthly funding archive crosses the holdout boundary.
Reproduce with `python3 futures.py fetch`,
`sha256sum -c SHA256SUMS-futures`, then `python3 futures.py evaluate`.

Reproduce attempt 24 with `python3 alt_models.py spectral`.

Reproduce attempt 25 with `python3 alt_models.py hmm`.

Reproduce attempt 26 with `python3 alt_models.py route`.

Reproduce attempt 27 with `python3 alt_models.py analog`.

**Updated shot decision:** These eight attempts did not produce a
shot-eligible candidate. The earlier retrospectively selected 400-rule
winner remains the highest raw development hit rate overall (201/365,
55.07%, adjusted p=1.0). In attempt 20, the top fixed booster hit
197/365 (53.97%, adjusted p=0.64195); the depth-six forest with leaf
size 15 earned +2.95% after fees against −9.45% holding but reached
only 52.60% accuracy. The repeated 365-day development window and
unverified on-chain vintages make any such outperformance exploratory.
No evaluation on the fixed holdout was made; shot count remains 1.

The refreshed [idea queue](ATTEMPTS.md) includes marked Hawkes intensities,
factor-neutral targets, online changepoints, vintage audits, dated-futures
carry, and search-aware null simulations.

## Structural methods and validation

Attempt 28 used the fixed historical trade prefix from attempt 15. Its
test NLL was 14.366524 versus 14.860832 for homogeneous Poisson
(+3.33% improvement). This is one intraday sample, not evidence for
a 365-day direction forecast. Reproduce with `python3 structural.py hawkes`.

| Attempt | Candidate | Hits | One-sided p (adjusted where relevant) | Net return |
| --- | --- | ---: | ---: | ---: |
| 29 | Direct ridge (same inputs) | 167/365 (45.75%) | 0.95309640 | -41.28% |
| 29 | Residual + predicted market factor | 174/365 (47.67%) | 0.82693903 | -31.49% |
| 30 | Online changepoint posterior | 188/365 (51.51%) | 0.30036999 | -18.20% |

Buy-and-hold returned −9.45% across these comparisons. Reproduce attempts
29 and 30 with `python3 structural.py factor` and
`python3 structural.py changepoint`, respectively.

Attempt 31 verified the three Coin Metrics response hashes and audited their
schema. Coin Metrics days without timestamp proof: 1072; all eight derived columns are excluded from
candidate consideration. A delayed-revision fixture returned the original
value at the forecast origin and the revision only after its release.
The ablation scored 189/365 (51.78%), p=0.26499499, family p=0.26499499, net=-34.02%, hold=-9.45%. The remaining market features use completed
exchange windows; the archive does not establish delivery latency at the
forecast boundary, which would need verification before any shot.
Reproduce with `sha256sum -c SHA256SUMS-chain` and
`python3 evidence.py vintage`.

Attempt 32: Max of 400 rules: 201/365 observed, null 95%=214.0, null exceedances=970/999, p=0.97100, family p=1.00000.
Nested rule selector: 169/365 observed, null 95%=197.1, null exceedances=935/999, p=0.93600, family p=1.00000.
This conditional null preserves run structure within each 14-day sign
block, weekday sign counts, and the original return magnitude sequence;
the sign sequence can break at block boundaries. The rule matrix is held
fixed rather than regenerated from surrogate returns, so the null is a
sensitivity check, not a fully simulated market or a holdout p-value.
Reproduce with `python3 evidence.py null`.

Attempt 33 (`python3 adaptive.py experts`):
  - Equal-weight experts: 192/365 (52.60%), p=0.17306097, family p=0.17306097, net=-10.45%, hold=-9.45%
  - Discounted-loss experts: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-2.68%, hold=-9.45%

Attempt 34 (`python3 adaptive.py fractional`):
  - Fractional log close d=0.35: 192/365 (52.60%), p=0.17306097, family p=0.34612194, net=-20.61%, hold=-9.45%
  - Fractional log close d=0.65: 194/365 (53.15%), p=0.12473913, family p=0.24947827, net=-12.59%, hold=-9.45%

Attempt 35 (`python3 adaptive.py robust`):
  - Median of disjoint 84-day training experts: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-20.20%, hold=-9.45%

None of attempts 28–35 qualified for shot 2. The best overall raw
development result remains the retrospectively chosen 201/365 (55.07%)
rule, with family-adjusted p=1.0. No holdout data were opened.

Structural experiments use the existing pre-holdout calendars.
See the [attempt log and queue](ATTEMPTS.md).

## Derivatives, trade-level checks, and new model families

Attempt 36: Fixed quarterly COIN-M contracts were kept separate from perpetuals. Maturity is measured in calendar days; missing quotes/slope are flagged. The curve is delayed one additional UTC day; archival availability is not proven.
  - Carry coverage: near 707/707, two contracts 665/707.
  - Matched daily reference: 178/365 (48.77%), p=0.69963001, family p=0.69963001, net=-29.79%, hold=-9.45%
  - Dated-futures carry curve: 180/365 (49.32%), p=0.62323547, family p=0.62323547, net=-25.53%, hold=-9.45%

Reproduce: `python3 archives.py fetch-carry`, `sha256sum -c SHA256SUMS-dated`,
then `python3 archives.py carry`.

Attempt 37 used all aggregate trades for one fixed day, not isolated
prefixes or all raw individual fills. Exact and proxy bucket sizes used
the same preceding seven days of volume. It checks the estimator, not
direction predictability.

- 2,046,567 aggTrades, 105 complete volume buckets, max daily reconciliation error 0.00000000%.
- Trade-order VPIN 0.176200; five-minute VPIN proxy 0.158105; five-minute time-clock mean imbalance 0.213958.

Reproduce: `python3 archives.py fetch-trades`, `sha256sum -c SHA256SUMS-full-trades`,
then `python3 archives.py vpin`.

Attempt 38 recovered 101/101 Monday snapshots. The metrics capture open
interest and taker flow, not individual liquidation events. Forward-held
features include age since the last snapshot and are delayed by one full
UTC day, which does not establish historical publication vintages.

- Open interest and taker positioning: 174/365 (47.67%), p=0.82693903, net=-31.62%.
- Matched daily reference: 178/365 (48.77%), p=0.69963001, net=-29.79%; buy-and-hold: -9.45%.

Reproduce: `python3 archives.py fetch-positioning`, `sha256sum -c SHA256SUMS-positioning`,
then `python3 archives.py positioning`.

### Attempt 39: `python3 explore.py symbolic`

- Nested symbolic policy: 175/365 (47.95%), p=0.79882186, family p=0.79882186, net=-26.99%, hold=-9.45%
- Retrospective max: 212/365, null 95%=223.0, null exceedances=484/499, family p=1.0000.
- Nested selection: 175/365, null 95%=198.0, null exceedances=384/499, family p=1.0000.

The symbolic search pre-generated expressions without labels. On every
surrogate it reran the full nested selection and recorded the maximum
across all expressions. Like attempt 32, it held the causal observed
feature paths fixed: these are conditional diagnostics, not shot p-values.
With the same daily, hourly and five-minute inputs as attempt 17, the
symbolic search set a new retrospective campaign high of 212/365 (58.08%).
That result was below 60%, was selected after scoring, and did not
outperform the conditional null. The nested result was 175/365 (47.95%).

### Attempt 40: `python3 explore.py kernel`

- RBF margin C=0.1: 177/365 (48.49%), p=0.73500501, family p=1.00000000, net=-32.01%, hold=-9.45%
- RBF margin C=1.0: 191/365 (52.33%), p=0.20117814, family p=0.40235628, net=-13.11%, hold=-9.45%

### Attempt 41: `python3 explore.py cost`

- Weighted net-payoff logistic: 186/365 (50.96%), p=0.37676453, family p=0.37676453, net=-7.18%, hold=-9.45%

### Attempt 42: `python3 explore.py network`

- Matched BTC panel logistic: 176/365 (48.22%), p=0.76813397, family p=0.76813397, net=-22.64%, hold=-9.45%
- Signed rank lead-lag network: 171/365 (46.85%), p=0.89551134, family p=0.89551134, net=-22.41%, hold=-9.45%

### Attempt 43: `python3 explore.py markov`

- Sign-context Markov backoff: 187/365 (51.23%), p=0.33773235, family p=0.67546469, net=-47.42%, hold=-9.45%
- Sign-context and logistic blend: 183/365 (50.14%), p=0.50000000, family p=1.00000000, net=-41.41%, hold=-9.45%

None of attempts 36–43 qualified for shot 2, so it remains sealed.
The RBF model at C=1.0 was the most accurate fixed forecast in this
batch. The weighted-payoff logistic had the strongest strategy return
in this batch, beating buy-and-hold by 2.27 percentage points despite
near-coin-flip accuracy. Dated futures and positioning archives did not
establish publication vintages; the exploratory results are not shot
candidates. See [ATTEMPTS.md](ATTEMPTS.md) for the updated queue.

## External inputs and robustness tests

Attempt 44: Binance describes [BVOL](https://www.binance.com/en-IN/eoptions-data/BTCUSDT/volatility-index) as 30-day implied volatility from tradeable options. The model uses the last Monday observation, weekly change and age, one full UTC day late. Deribit was excluded: [its terms, §4.6](https://statics.deribit.com/files/TermsofServiceDeribit.pdf) restrict non-personal use without approval. The Binance archive establishes calculation timestamps but not original publication vintages.

- BTC options-implied index: 101/101 Mondays.
- Matched daily reference: 178/365 (48.77%), p=0.69963001, family p=0.69963001, net=-29.79%, hold=-9.45%
- BTC option-implied volatility index: 173/365 (47.40%), p=0.85242022, family p=0.85242022, net=-33.37%, hold=-9.45%

Reproduce: `python3 sources.py fetch-options`, `sha256sum -c SHA256SUMS-options`, then `python3 sources.py options`.

Attempt 45: [Binance.US](https://support.binance.us/en/articles/9843310-introducing-historical-market-data-from-binance-us-download-for-free) supplies free programmatic market-history downloads, used without an account. Both quotes are USDT, and prices with no volume are not treated as fresh. One additional full UTC-day delay does not prove original publication timing.

- Same-quote venue closes: 706/707 Binance.US candles, 706 positive-volume days.
- Matched daily reference: 178/365 (48.77%), p=0.69963001, family p=0.69963001, net=-29.79%, hold=-9.45%
- Binance.US vs global BTC/USDT premium: 171/365 (46.85%), p=0.89551134, family p=0.89551134, net=-20.01%, hold=-9.45%

Reproduce: `python3 sources.py fetch-us`, `sha256sum -c SHA256SUMS-us`, then `python3 sources.py premium`.

Attempt 46: This checks existence of fixed public ZIP objects, not absence of liquidations. The Binance archive [maintainer notes](https://github.com/binance/binance-public-data/issues/337) USD-M removal and COIN-M discontinuation. ByKaranteli's [public mirror](https://github.com/bykarantelicom/crypto-datasets) starts collecting liquidations in July 2026, outside development, and was not downloaded. No comparable daily liquidation forecast ran.

- Liquidation archive availability: 2/10 fixed spot-checks; 0/6 comparable-window spot-checks.

Reproduce: `python3 sources.py liquidation`.

Attempt 47 (`python3 reframes_more.py hysteresis`): The forecast retains the preceding position inside each band and starts flat. A daily long, or flat, still counts as the direction for that day.

- Daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Probability hysteresis width=0.02: 185/365 (50.68%), p=0.41709779, family p=0.83419557, net=-16.19%, hold=-9.45%
- Probability hysteresis width=0.05: 169/365 (46.30%), p=0.92867188, family p=1.00000000, net=-23.59%, hold=-9.45%

Attempt 48 (`python3 reframes_more.py rebuilt_null`): Unlike attempt 32, this null regenerates all lagged candle and imbalance features, then reselects the nested model on every path. Return magnitudes and volume are fixed, and signs are shuffled in weekday-aligned 14-day blocks within magnitude strata. A synthetic reflected path is still not an exchange simulator or a shot p-value.

- Rebuilt retrospective max: 201/365, null 95%=215.0, exceedances=195/199, family p=1.0000.
- Rebuilt nested: 169/365, null 95%=200.0, exceedances=188/199, family p=1.0000.

Attempt 49 (`python3 reframes_more.py scaled`): The feature set and alpha are held fixed. Both ridge variants use the same observations after a 20-day warm-up.

- Unscaled ridge return: 170/365 (46.58%), p=0.91326945, family p=0.91326945, net=-39.37%, hold=-9.45%
- Volatility-scaled ridge return: 169/365 (46.30%), p=0.92867188, family p=0.92867188, net=-49.54%, hold=-9.45%

Attempt 50 (`python3 reframes_more.py jumps`): Bipower variation measures adjacent products of hourly absolute returns. The excess realized variance is signed by the largest hourly move.

- Bipower and signed jump share: 192/365 (52.60%), p=0.17306097, family p=0.17306097, net=-8.06%, hold=-9.45%

Attempt 51 (`python3 reframes_more.py rank_reversal`): BTC rank, four-day rank movement, alt rank dispersion and its interaction with BTC's prior return are available before the target close.

- Matched BTC-only logit: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-20.95%, hold=-9.45%
- Cross-asset rank drift and reversal: 159/365 (43.56%), p=0.99405682, family p=0.99405682, net=-44.18%, hold=-9.45%

Attempt 52 found a separate, permitted liquidation source. [Tardis's
CSV docs](https://docs.tardis.dev/downloadable-csv-files/overview) make
historical first-of-month files available without a key, and its
[research terms](https://docs.tardis.dev/faq/general) allow sharing
statistics without redistributing raw records. The 24 UTC sample days
contained 33,004 captured BTCUSDT events, not all market liquidations:
the source [documents Binance's snapshot feed](https://docs.tardis.dev/historical-data-details/binance-futures).
The model delays the sampled level and imbalance by a full day, holds
them forward with observation age, and does not invent observations
between samples. Capture timestamps do not establish original
publication vintages.

- First-of-month liquidation pressure: 190/365 (52.05%), p=0.23186603, net=-18.70%.
- Matched daily reference: 178/365 (48.77%), p=0.69963001, net=-29.79%; buy-and-hold: -9.45%.

Reproduce: `python3 liquidation_sample.py fetch`,
`sha256sum -c SHA256SUMS-liquidations`, then `python3 liquidation_sample.py evaluate`.

**Shot decision:** None of attempts 44–52 qualified for shot 2. The
best fixed forecast and strategy in this batch used bipower and signed
jump variation: 192/365 (52.60%), p=0.17306, and -8.06% after fees
versus -9.45% holding. The earlier symbolic search's retrospective
212/365 (58.08%, adjusted conditional p=1.0) remains the highest raw
development accuracy. No holdout data were opened. Options, premium,
and liquidation publication vintages remain unverified for shot purposes.

## Temporal models, training range, and nested ensembles

Attempt 53: The network fits eight channels per layer on sequences of at most 12 past rows. Standardization is fit on each training prefix; the optimizer uses at most 35 L-BFGS iterations and L2=0.04.

- tcn: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-9.90%, hold=-9.45%

Reproduce: `python3 temporal.py tcn`.

Attempt 54: The final query attends only to its 12 completed feature tokens (including itself), with fixed positional inputs, a feature projection, residual and feed-forward layer. It uses the same fixed optimizer and L2 settings as the TCN.

- transformer: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-30.28%, hold=-9.45%

Reproduce: `python3 temporal.py transformer`.

Attempt 55: The matched cutoff still uses the same 365 targets. Only the training start differs. Binance Vision supplies both samples with no venue or quote change.

- Earlier same-venue history: 1218 consecutive BTC/USDT daily candles.
- January 2021 start: 193/365 (52.88%), p=0.14757978, family p=0.14757978, net=2.65%, hold=-9.45%
- September 2017 start: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-14.49%, hold=-9.45%

Reproduce: `python3 history.py fetch` and `sha256sum -c SHA256SUMS-early`, then `python3 history.py compare`.

Attempt 56: The discrete transfer-entropy estimate is conditional mutual information with two known BTC signs, smoothed with half-counts. The two selected alt columns are fitted separately in each prior training window. Candidate indices are zero-based in the existing panel order ETH, BNB, ADA, DOGE, SOL, XRP.

- Matched BTC-only: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-22.41%, hold=-9.45%
- All six lagged alt returns: 165/365 (45.21%), p=0.97031384, family p=1.00000000, net=-35.74%, hold=-9.45%
- Top-two conditional information: 172/365 (47.12%), p=0.87526087, family p=1.00000000, net=-30.26%, hold=-9.45%
- Top alt indices:bits by fold: 5:0.0179/2:0.0160, 2:0.0119/5:0.0108, 2:0.0106/5:0.0097.

Reproduce: `python3 history.py entropy`.

Attempt 57: A monotone regularized mapping uses only earlier 90-day-block forecast scores and their outcomes. The ten experts are daily and flow logistics, reservoir, boosting, forest, symbolic, return quantiles, analog, TCN, and transformer. No external publication-uncertain series (on-chain, futures, options or liquidation archives) is included.

- Ten-expert equal weights: 185/365 (50.68%), p=0.41709779, family p=0.41709779, net=-2.28%, hold=-9.45%
- calibration: 195/365 (53.42%), p=0.10448866, family p=0.10448866, net=23.35%, hold=-9.45%
- equal weights: Brier=0.254344, log loss=0.702051.
- calibrated: Brier=0.249974, log loss=0.693096.

After verifying the daily, hourly and five-minute manifests, run
`python3 combiner.py build` once, then `python3 combiner.py calibration`.

Attempt 58: Class-conditional conformal scores use only earlier out-of-fold ensemble predictions. The raw mixture breaks ties on empty or double sets. Time dependence and refitting mean that the nominal 90% level is not a formal coverage guarantee.

- Ten-expert equal weights: 185/365 (50.68%), p=0.41709779, family p=0.41709779, net=-2.28%, hold=-9.45%
- conformal: 185/365 (50.68%), p=0.41709779, family p=0.41709779, net=-2.28%, hold=-9.45%
- Empirical set coverage 93.42%; empty 0, singleton 47, double 318.

Using the same prior-only ledger, run `python3 combiner.py conformal`.

Attempt 59: A three-block prior forecast ledger trains the correctness classifier with confidence, inter-expert spread and past market state. It flips the daily expert only where estimated correctness falls below 0.45.

- Daily expert: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- meta: 195/365 (53.42%), p=0.10448866, family p=0.10448866, net=-17.50%, hold=-9.45%
- Meta flips: 52/365.

Using the same prior-only ledger, run `python3 combiner.py meta`.

Attempt 60: Stacking chooses among three fixed penalty strengths on the last inner 90-day block, then refits on all inner calls before making outer predictions. No outer outcome enters an expert or stacker's corresponding fit.

- Ten-expert equal weights: 185/365 (50.68%), p=0.41709779, family p=0.41709779, net=-2.28%, hold=-9.45%
- stack: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-32.05%, hold=-9.45%
- Prior inner-block strengths: [0.03, 0.03, 0.03].

Using the same prior-only ledger, run `python3 combiner.py stack`.

None of attempts 53–60 qualified for shot 2. The highest raw accuracy
overall remains the retrospectively chosen 212/365 (58.08%) symbolic
expression, with search-aware adjusted p=1.0. The holdout stayed sealed.
Historical archive timestamps do not establish original delivery at
the forecast boundary; this is still a development comparison.

## Calibrated-ensemble robustness and follow-ups

Reproduce attempts 61–66 and 68–71 after `python3 combiner.py build` as above.
All new analyses use the original 365 development dates; shot 2 stays sealed.

**61 — Paired block bootstrap** (`python3 ensemble_audit.py bootstrap`).
Against holding, +36.23% relative wealth; family 95% intervals: 7d [+0.53%, +101.17%], 14d [+2.17%, +104.68%], 28d [+1.96%, +100.97%]. Against equal weights, +26.23%; respective intervals [−26.65%, +108.03%], [−24.06%, +109.28%], [−23.45%, +109.03%]. The lower bounds versus equal weights did not clear zero.
The bootstrap resamples paired daily log-wealth differences including original
transaction debits, not regenerated trades at bootstrap seams. It conditions
on these development forecasts and does not correct for earlier model search.

**62 — Rebuild calibrated ensemble across alternative fold partitions** (`python3 ensemble_audit.py partitions`).
- Calibrated folds 73/73/73/73/73: 184/365 (50.41%), p=0.45832238, family p=0.91664477, net=-9.44%, hold=-9.45%
- Equal-weight folds 73/73/73/73/73: 185/365 (50.68%), p=0.41709779, family p=0.41709779, net=-0.30%, hold=-9.45%
- Calibrated folds 182/183: 194/365 (53.15%), p=0.12473913, family p=0.24947827, net=15.74%, hold=-9.45%
- Equal-weight folds 182/183: 189/365 (51.78%), p=0.26499499, family p=0.26499499, net=-5.83%, hold=-9.45%
The five-fold result was effectively tied with holding (a 0.01 percentage-point lead after rounding), and worse than equal weights. Neither split cleared the accuracy gate.

**63 — Reprice the calibrated ensemble and decompose turnover** (`python3 ensemble_audit.py fees`).
- Calibrated: 340/365 long days and 44 position changes; equal weights: 198/365 and 156 changes. Break-even versus holding: 94.8 bps/change.
- At 0, 10, 25, 50, 100 and 200 bps, calibrated returns were +37.72%, +31.78%, +23.35%, +10.46%, −11.50% and −43.39%; equal weights +44.41%, +23.54%, −2.28%, −33.93%, −69.89% and −93.82%; holding −9.45%.
- Fold 1: +2.31% vs −23.55% holding; fold 2: +52.87% for both; fold 3: −21.13% vs −22.52%.
The fee gate cleared at 25 and 50 bps, but most of the edge over holding came from fold 1.

**64 — Audit ensemble choices under a paired circular-shift null** (`python3 ensemble_audit.py null`).
- Max of five policies: 195/365; relative wealth maximum +36.23%.
- Accuracy null exceedances 57/199; family p=0.5800.
- Relative wealth null exceedances 0/199; family p=0.0100.
The wealth signal cleared the exploratory conditional gate, not the directional gate. Circular alignment is a stress-test assumption, not exchangeability under changing regimes. The frozen expert scores were trained on real labels: the null does not account for the campaign-wide search or refit the underlying models.

**65 — Audit leave-one-family-out ensemble calibration** (`python3 ensemble_followup.py ablate`).
- Full calibration: 195/365 (53.42%), p=0.10448866, family p=0.10448866, net=23.35%, hold=-9.45%
- Omit linear: 193/365 (52.88%), p=0.14757978, family p=0.59031913, net=18.11%, hold=-9.45%
- Omit sequence: 194/365 (53.15%), p=0.12473913, family p=0.49895654, net=11.39%, hold=-9.45%
- Omit trees: 192/365 (52.60%), p=0.17306097, family p=0.69224388, net=25.36%, hold=-9.45%
- Omit other nonlinear: 184/365 (50.41%), p=0.45832238, family p=1.00000000, net=-15.73%, hold=-9.45%
The full and reduced mixtures are all development-only; family p-values account for the four omissions.

**66 — Compare online and frozen ensemble calibration** (`python3 ensemble_followup.py online`).
- Frozen calibration: 195/365 (53.42%), p=0.10448866, family p=0.10448866, net=23.35%, hold=-9.45%
- Frozen calibration Brier score: 0.249974.
- Online calibration: 199/365 (54.52%), p=0.04690360, family p=0.04690360, net=8.52%, hold=-9.45%
- Online calibration Brier score: 0.250234.
The online calibrator predicts each target before using its outcome, resets to the same prior-only fit at each fold, and uses learning rate .025.

**67 — Compare era-weighted logistic fits on the extended history** (`python3 ensemble_followup.py recency`).
- Unweighted long history: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-14.49%, hold=-9.45%
- Half-life 180d: 181/365 (49.59%), p=0.58290221, family p=1.00000000, net=-17.69%, hold=-9.45%
- Half-life 540d: 195/365 (53.42%), p=0.10448866, family p=0.20897732, net=-4.69%, hold=-9.45%
Reproduce after verifying `SHA256SUMS-early`. Sample weights sum to the number of training rows in each fit so total nominal regularization weight does not change.

**68 — Compare a fee-aware band against frozen calibrated calls** (`python3 ensemble_followup.py policy`).
- Frozen calibration: 195/365 (53.42%), p=0.10448866, family p=0.10448866, net=23.35%, hold=-9.45%
- Nested fee-aware band: 193/365 (52.88%), p=0.14757978, family p=0.14757978, net=20.88%, hold=-9.45%
- Prior-selected entry/exit bands: 0.50/0.50, 0.55/0.45, 0.55/0.45; 36 position changes.
Selection uses the last inner block excluding its terminal execution mark at the outer boundary. The strategy starts flat and carries positions across outer folds.

Across attempts 61–68, calibrated and fee-aware variants sometimes improved
simulated returns, but none met the directional shot gate. The best
development accuracy overall remains the retrospectively selected symbolic
result, 212/365 (58.08%), search-aware adjusted p=1.0. The result most
important to verify next is whether the calibrated strategy outperforms a
matched high-exposure timing placebo after a predeclared feature lag.
The historical exchange archives do not establish original delivery latency;
no holdout was opened.

**69 — Exposure-matched timing placebo** (`python3 ensemble_audit.py placebo`).
Frozen calibration +23.35% net; matched placebo median −13.20%, 95% range [−31.26%, +9.68%], 7/4,999 exceeded or matched (p=0.0016).
The randomization preserves exposure, each state’s run lengths, endpoints,
and turnover within each fold. It tests random placement of these runs,
not whether their observed ordering was independent of prior market regimes.

**70 — One-day dissemination buffer** (`python3 ensemble_audit.py delay`).
- Original timing calibration: 195/365 (53.42%), p=0.10448866, family p=0.10448866, net=23.35%, hold=-9.45%
- One-day stale calibration: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-9.90%, hold=-9.45%
- One-day stale equal weights: 174/365 (47.67%), p=0.82693903, family p=0.82693903, net=-35.86%, hold=-9.45%
The one-day lag cut accuracy and reversed the apparent after-fee edge; the original unbuffered fit is not a shot candidate.
The fixed holdout remained sealed.

**71 — Expanding sign-rate controls** (`python3 ensemble_followup.py controls`).
- Always long and expanding sign rate both called up on all 365 days: 182/365 (49.86%), net −9.90% versus −9.45% holding; expanding Brier 0.250371.
- Weekday sign rate: 175/365 (47.95%), p=0.79882186, family p=1.00000000, net −29.89%, Brier 0.251160, long 278/365 days.
- Frozen calibration: 195/365 (53.42%), net +23.35%, Brier 0.249974, long 340/365 days.
The weekday is the UTC date on which the target candle opens. The always-long
strategy pays for entry and exit; the holding benchmark does not. The weekday
control missed both progress gates. The expanding sign rate explains why a
long bias is plausible, but it does not reproduce the fitted timing return.

## Queue experiments and fresh development tests

The 365 development targets are unchanged; no holdout was used. Build the
existing `combiner.py` ledger before attempts 72, 74 and 75.

**72 — Shrink ensemble forecasts toward a causal weekday prior** (`python3 queued.py calendar`).
- Frozen ensemble: 195/365 (53.42%), p=0.10448866, family p=0.10448866, net=23.35%, hold=-9.45%
- Frozen ensemble Brier=0.249974.
- Calendar shrinkage: 185/365 (50.68%), p=0.41709779, family p=0.41709779, net=-17.28%, hold=-9.45%
- Calendar shrinkage Brier=0.250370.
The mixing weight is fixed at one half; the weekday prior updates only after each completed target.

**73 — Select a BTC training era inside each development fold** (`python3 queued.py eras`).
- Expanding long history: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-14.49%, hold=-9.45%
- Nested era selector: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-14.49%, hold=-9.45%
- Prior-selected lengths: expanding, expanding, expanding days (or expanding).
The three choices are compared only on chronological inner predictions. Reproduce after verifying `SHA256SUMS-early`.

**74 — Learn a self-supervised BTC feature-window representation** (`python3 queued.py reconstruction`).
- Daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Supervised temporal CNN: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-9.90%, hold=-9.45%
- Future-window encoder: 176/365 (48.22%), p=0.76813397, family p=0.76813397, net=-36.50%, hold=-9.45%
The ridge encoder never fits an input–target pair crossing the outer cutoff. The supervised TCN comparison uses the matching fold scores in the expert ledger.

**75 — Attribute calibrated excess wealth by UTC weekday** (`python3 queued.py calendar_payoff`).
- Monday: relative wealth contribution +10.04%, family 95% CI [-4.93%, +34.92%].
- Tuesday: relative wealth contribution +16.43%, family 95% CI [+1.17%, +50.60%].
- Wednesday: relative wealth contribution +24.36%, family 95% CI [-7.44%, +72.36%].
- Thursday: relative wealth contribution -10.18%, family 95% CI [-40.05%, +44.65%].
- Friday: relative wealth contribution +12.20%, family 95% CI [+10.53%, +13.62%].
- Saturday: relative wealth contribution -0.23%, family 95% CI [-2.65%, +1.35%].
- Sunday: relative wealth contribution +9.80%, family 95% CI [-3.08%, +36.86%].
- Total: relative wealth contribution +75.94%, family 95% CI [-8.76%, +252.57%].
Debits stay on their realized dates. Weekday contributions multiply to the total on the wealth scale; the family-wise intervals condition on these two fitted strategies.

**76 — Test rank-normalized nonlinear daily interactions** (`python3 fresh.py copula`).
- Rank-only logit: 204/365 (55.89%), p=0.01389237, family p=0.01389237, net=-5.20%, hold=-9.45%
- Rank-interaction logit: 193/365 (52.88%), p=0.14757978, family p=0.14757978, net=-28.26%, hold=-9.45%
Use the existing expert ledger's daily inputs. Midranks and tail clipping are defined by training rows only; this tests product interactions, not a fitted joint copula.

**77 — Test normalized ordered areas of intraday price and flow** (`python3 fresh.py areas`).
- Matched daily+hourly: 174/365 (47.67%), p=0.82693903, family p=0.82693903, net=-34.13%, hold=-9.45%
- Ordered path area augmentation: 185/365 (50.68%), p=0.41709779, family p=0.41709779, net=-20.93%, hold=-9.45%
The added features are the three antisymmetric second-order areas on a completed UTC day, not trade-level signatures. Verify the standard daily and hourly source manifests.

**78 — Retrain rank models under a first-order sign null** (`python3 fresh.py markov`).
- Pre-development P(up|down)=0.5509, P(up|up)=0.4682.
- Maximum 204/365 across two policies; Markov exceedances 12/399, conditional family p=0.0325.
Only the 365 development signs are simulated. The pre-development signs, observed feature path, and first-order transition estimates are fixed; later simulated folds refit on previous simulated outcomes. This is not a reconstructed-market null: simulated signs and observed lagged-return features need not be jointly coherent.

**79 — Adapt BTC logistic training to recent covariate shift** (`python3 fresh.py shift`).
- Unweighted matched logit: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Density-ratio weighted logit: 181/365 (49.59%), p=0.58290221, family p=0.58290221, net=-26.99%, hold=-9.45%
- Effective training counts: 626/677, 417/799, 554/921.
The nuisance classifier estimates training-only recent-versus-older density odds. We clip old-row weights to .2–5 before normalizing all weights to mean one.

**80 — Stress the rank-only signal with alternate folds** (`python3 fresh.py rank_stress`).
- Standardized daily 182/183: 179/365 (49.04%), p=0.66226765, family p=1.00000000, net=-25.05%, hold=-9.45%
- Rank-only daily 182/183: 189/365 (51.78%), p=0.26499499, family p=0.52998998, net=-30.09%, hold=-9.45%
- Standardized daily 73/73/73/73/73: 182/365 (49.86%), p=0.54167762, family p=1.00000000, net=-32.28%, hold=-9.45%
- Rank-only daily 73/73/73/73/73: 201/365 (55.07%), p=0.02968616, family p=0.05937233, net=-12.11%, hold=-9.45%
The rank-only accuracy advantage survived both partitions, but the strategy lost to holding in both; the return gate failed.

No policy in attempts 72–80 qualified for shot 2. The highest raw
development hit count overall remains 212/365 (58.08%) from the earlier
retrospectively selected symbolic search (search-aware adjusted p=1.0).
No development outcome changes the fixed holdout or availability rules.
The holdout stayed sealed. The next data question is whether intraday
relative rank is measurable from keyless session archives with the
forecast-boundary timing documented.

## Reconstruction, latency and path-dependent model tests

All results below are on the same 365 development dates. Rebuild the
existing expert ledger for the matched daily inputs; no new external archives
or fixed-holdout prices were accessed.

**81 — Test masked flow reconstruction with a daily skip connection** (`python3 ladder.py masked`).
- Matched daily logistic: 187/365 (51.23%), p=0.33773235, family p=0.33773235, net=-22.38%, hold=-9.45%
- Masked reconstruction residuals: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-30.13%, hold=-9.45%
The decoder fits only complete historical windows; the matched daily control drops the same seven warm-up rows. The earlier future-window codec on matching dates scored 176/365.

**82 — Test a volatility-triggered BTC training window** (`python3 ladder.py trigger`).
- Expanding long-history control: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-14.49%, hold=-9.45%
- Volatility-triggered window: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=10.88%, hold=-9.45%
- Training rows by fold: [260, 382, 504].
A trigger starts a new run of three same-direction threshold crossings, and cannot reduce training below 180 rows. Verify the daily and early BTC manifests.

**83 — Compare asymmetric Student-t and baseline sign probabilities** (`python3 ladder.py distributions`).
- Gaussian residuals: 169/365 (46.30%), p=0.92867188, family p=0.92867188, net=-49.54%, hold=-9.45%
- Empirical residuals: 171/365 (46.85%), p=0.89551134, family p=1.00000000, net=-47.55%, hold=-9.45%
- Two-piece Student-t residuals: 169/365 (46.30%), p=0.92867188, family p=1.00000000, net=-47.86%, hold=-9.45%
- Prior-fitted left/right Student-t scales: 0.834/0.844, 0.846/0.849, 0.835/0.841.
All three policies share one ridge location model and causal trailing volatility. Only the distribution of its training residuals changes.

**84 — Train on delayed execution direction without moving the benchmark** (`python3 ladder.py lag_target`).
- Midnight-trained logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Midnight-trained logistic delayed strategy: net=-8.95%, hold=-9.59%.
- 01:00 UTC-trained logistic: 181/365 (49.59%), p=0.58290221, family p=0.58290221, net=-16.35%, hold=-9.45%
- 01:00 UTC-trained logistic delayed strategy: net=-9.02%, hold=-9.59%.
The target candle's second hourly open is 01:00 UTC. Both strategies use those same delayed marks and liquidate at the last daily close. This is a slippage sensitivity, not proof of historical delivery timestamps.

**85 — Test flow residuals with signed weekly-trend interactions** (`python3 paths.py orthogonal_flow`).
- Raw additive daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Orthogonal flow with signed-trend interactions: 196/365 (53.70%), p=0.08673055, family p=0.08673055, net=3.99%, hold=-9.45%
A training-only ridge removes fitted dependence on volume and range. Ridge residualization does not guarantee statistical independence.

**86 — Rebuild BTC paths under a volatility-conditioned sign null** (`python3 paths.py rebuilt_rank`).
- Pre-development P(up) in low/down, low/up, high/down, high/up states: 0.5269, 0.4936, 0.5800, 0.4479.
- Rebuilt maximum 204/365, null 95%=208.0; 26/199 exceedances, conditional family p=0.1350.
Quote volume and return magnitudes stay fixed, candle shapes and taker flow are reflected when the sign changes, and both rank models are re-fitted to each path. The result is conditional on the magnitude path and does not adjust for earlier campaign searches.

**87 — Test causal fast and slow Kalman drift features** (`python3 paths.py kalman`).
- Matched daily logistic: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-23.80%, hold=-9.45%
- Daily logistic with filtered drift: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-18.01%, hold=-9.45%
The two states use fixed process-to-observation noise ratios .002 and .05. Both forecast tapes drop the same 20 warm-up returns.

**88 — Test additive nonlinear marginals on daily rank features** (`python3 paths.py splines`).
- Rank-only matched logistic: 204/365 (55.89%), p=0.01389237, family p=0.01389237, net=-5.20%, hold=-9.45%
- Additive spline rank logistic: 200/365 (54.79%), p=0.03749517, family p=0.03749517, net=14.80%, hold=-9.45%
All hinge knots and normal-score marginal references are training-only. This tests separate nonlinear marginals, not pairwise feature interactions.

No policy in attempts 81–88 cleared the directional shot gates. The
overall raw maximum remains the earlier retrospectively selected
symbolic search at 212/365 (58.08%, search-adjusted p=1.0).
The fixed holdout stayed sealed. Follow up on the positive return of
volatility-triggered training with length-matched and timing controls,
and keep exchange data vintage checks separate from historical simulation.

## Rank-spline stress tests and new development models

All attempts keep the same 365 development targets and do not open shot 2.
Rebuild the existing `combiner.py` ledger as above for commands that use it.

**89 — Refit spline margins under fixed alternative folds** (`python3 rank_audit.py folds`).
- Rank-only 182/183: 189/365 (51.78%), p=0.26499499, family p=0.52998998, net=-30.09%, hold=-9.45%
- Rank-spline 182/183: 194/365 (53.15%), p=0.12473913, family p=0.24947827, net=4.81%, hold=-9.45%
- Rank-only 73/73/73/73/73: 201/365 (55.07%), p=0.02968616, family p=0.05937233, net=-12.11%, hold=-9.45%
- Rank-spline 73/73/73/73/73: 198/365 (54.25%), p=0.05811486, family p=0.11622971, net=14.45%, hold=-9.45%
Both splits preserve the 365 development targets. All ranks, spline knots and coefficients are fitted on the corresponding training prefix.

**90 — Delay rank features without moving development targets** (`python3 rank_audit.py delays`).
- Rank-spline unlagged: 200/365 (54.79%), p=0.03749517, family p=0.03749517, net=14.80%, hold=-9.45%
- Rank-only 1d stale: 181/365 (49.59%), p=0.58290221, family p=1.00000000, net=-29.62%, hold=-9.45%
- Rank-spline 1d stale: 184/365 (50.41%), p=0.45832238, family p=0.91664477, net=-30.26%, hold=-9.45%
- Rank-only 2d stale: 176/365 (48.22%), p=0.76813397, family p=1.00000000, net=-34.85%, hold=-9.45%
- Rank-spline 2d stale: 177/365 (48.49%), p=0.73500501, family p=1.00000000, net=-21.12%, hold=-9.45%
Each delayed data set loses only the first training rows; target dates and execution marks are the same. This imposes a feature buffer, not evidence of archival dissemination timing.

**91 — Reprice rank-spline positions at six transaction fees** (`python3 rank_audit.py fees`).
- Spline long 201/365 days, 154 changes; rank-only long 185/365 days, 174 changes.
- Spline break-even fee versus holding: 40.4 bps per change.
- 0 bps: rank-spline +68.79%; rank-only +46.55%; holding -9.45%.
- 10 bps: rank-spline +44.69%; rank-only +23.13%; holding -9.45%.
- 25 bps: rank-spline +14.80%; rank-only -5.20%; holding -9.45%.
- 50 bps: rank-spline -22.00%; rank-only -38.74%; holding -9.45%.
- 100 bps: rank-spline -64.09%; rank-only -74.50%; holding -9.45%.
- 200 bps: rank-spline -92.48%; rank-only -95.64%; holding -9.45%.
- Fold 1: spline +8.31%; holding -23.55%.
- Fold 2: spline +38.83%; holding +52.87%.
- Fold 3: spline -23.65%; holding -22.52%.
Original entry and exit debits remain on their execution dates. Fold attribution does not reset the position at fold boundaries.

**92 — Rebuild both features and execution marks in the rank-family null** (`python3 rank_audit.py rebuilt`).
- Observed maximum across three policies: 204/365; relative wealth +26.78%.
- Hit count null exceedances 33/199; conditional family p=0.3400.
- Relative wealth null exceedances 6/199; conditional family p=0.0700.
This adjusts for the three tested rank models and two endpoints, not for the campaign-wide search. The sign process is conditional on the realized absolute-return and quote-volume paths. Hit and wealth maxima need not come from the same policy.

**93 — Stress volatility-triggered training against recent rolling fits** (`python3 queue_next.py trigger_stress`).
- Expanding 182/183: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-16.49%, hold=-9.45%
- Rolling 260d 182/183: 179/365 (49.04%), p=0.66226765, family p=0.66226765, net=-4.35%, hold=-9.45%
- Triggered 182/183: 179/365 (49.04%), p=0.66226765, family p=1.00000000, net=-1.10%, hold=-9.45%
- Triggered training counts for 182/183: [np.int64(260), np.int64(442)].
- Expanding 73/73/73/73/73: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-20.54%, hold=-9.45%
- Rolling 260d 73/73/73/73/73: 169/365 (46.30%), p=0.92867188, family p=0.92867188, net=-19.36%, hold=-9.45%
- Triggered 73/73/73/73/73: 182/365 (49.86%), p=0.54167762, family p=1.00000000, net=-5.16%, hold=-9.45%
- Triggered training counts for 73/73/73/73/73: [np.int64(260), np.int64(333), np.int64(406), np.int64(479), np.int64(552)].
The 260-day rolling control matches the original first-fold length, not the lengths of all triggered folds. Verify the daily and early-archive manifests.

**94 — Compare flow-split and single recency-weighted calibrators** (`python3 queue_next.py decayed`).
- Frozen calibration: 195/365 (53.42%), p=0.10448866, family p=0.10448866, net=23.35%, hold=-9.45%
- Frozen calibration Brier=0.249974.
- Single decayed calibration: 168/365 (46.03%), p=0.94188514, family p=0.94188514, net=-41.36%, hold=-9.45%
- Single decayed calibration Brier=0.252879.
- Flow-split decayed calibration: 173/365 (47.40%), p=0.85242022, family p=0.85242022, net=-42.33%, hold=-9.45%
- Flow-split decayed calibration Brier=0.254226.
Weights halve every 90 days. Each flow-specific head is fitted on at least 30 prior out-of-fold observations, otherwise it uses the single head. No new auxiliary input is used.

**95 — Compare robust quantile autoregression with two sign controls** (`python3 queue_next.py quantile_auto`).
- Last-return rank reversal: 186/365 (50.96%), p=0.37676453, family p=0.37676453, net=-32.98%, hold=-9.45%
- Median quantile AR: 179/365 (49.04%), p=0.66226765, family p=0.66226765, net=-20.80%, hold=-9.45%
- Interpolated quantile AR: 179/365 (49.04%), p=0.66226765, family p=0.66226765, net=-20.80%, hold=-9.45%
All three quantiles use the same standardized lagged horizons. Rearrangement makes them noncrossing before interpolation; the sign probability is clipped to the observed .25–.75 quantile range.

**96 — Fit hierarchical daily ordinal candle-state transitions** (`python3 queue_next.py ordinal`).
- Unconditional sign rate: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-9.90%, hold=-9.45%
- One-day ordinal state: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-33.92%, hold=-9.45%
- Hierarchical ordinal states: 192/365 (52.60%), p=0.17306097, family p=0.17306097, net=-33.22%, hold=-9.45%
A candle state crosses the signs of its body and close location. The joint state combines the most recent and third-most-recent candles; each fallback uses the equivalent of 20 parent observations.

The rank-spline return survived the two alternative partitions but did
not survive a full-day feature buffer or the 50-bps stress. Neither
endpoint of the rebuilt rank-family null cleared the exploratory .05
threshold. Attempts 89–96 did not justify shot 2. The campaign's best
raw development accuracy remains 212/365 (58.08%) from the earlier
retrospective symbolic search (search-adjusted p=1.0). The fixed holdout
stayed sealed.

## Execution timing, feature robustness, and alternative labels

The original 365 development target dates and the sealed holdout are
unchanged. Rebuild the existing expert ledger for commands that use it.

**97 — Reprice frozen rank calls at delayed execution marks** (`python3 rank_followups.py execution`).
- 00:00 UTC: spline +14.80%; rank-only -5.20%; holding -9.45%.
- 00:15 UTC: spline +11.84%; rank-only -3.86%; holding -9.41%.
- 01:00 UTC: spline +16.71%; rank-only -1.29%; holding -9.59%.
- 04:00 UTC: spline +8.08%; rank-only -7.31%; holding -9.55%.
The signals are unchanged; only the trade and holding entry marks differ. The strategy liquidates at the last daily close. Verify the daily and five-minute manifests.

**98 — Compare rank timings against exposure-and-turnover-matched placebos** (`python3 rank_followups.py timing_placebo`).
- Spline relative to rank-only: gross wealth factor 1.1518, fee-savings factor 1.0513, product 1.2109.
- Rank-only: 185/365 long days; observed -5.20%; matched median -41.96%; 38/4999 exceedances; adjusted p=0.0156.
- Rank-spline: 201/365 long days; observed +14.80%; matched median -41.74%; 2/4999 exceedances; adjusted p=0.0012.
Within-fold shuffles preserve the number of long days, all run lengths and the endpoint positions. This is conditional timing evidence, not a path-rebuilt or campaign-wide null.

**99 — Condition hierarchical candle-state rates on weekly dispersion** (`python3 rank_followups.py dispersion`).
- One-day ordinal parent: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-33.92%, hold=-9.45%
- Weekly-dispersion ordinal states: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-32.34%, hold=-9.45%
The seven returns are all completed before the target, and the volatility threshold is fitted on training rows only. Both controls use the same warm-up.

**100 — Shrink flow-specific calibration toward a shared response** (`python3 rank_followups.py pooled`).
- Frozen calibration: 195/365 (53.42%), p=0.10448866, family p=0.10448866, net=23.35%, hold=-9.45%
- Frozen calibration Brier=0.249974.
- Single decayed logit: 170/365 (46.58%), p=0.91326945, family p=0.91326945, net=-37.27%, hold=-9.45%
- Single decayed logit Brier=0.252708.
- Pooled flow calibration: 172/365 (47.12%), p=0.87526087, family p=0.87526087, net=-42.73%, hold=-9.45%
- Pooled flow calibration Brier=0.253123.
The two recency-weighted logits use the same rows, weights and base mixture; the pooled fit adds only regularized slope and intercept deviations.

**101 — Ablate the first and last five-minute boundary bars** (`python3 signal_trials.py boundaries`).
- Daily-only logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Full prior day: 198/365 (54.25%), p=0.05811486, family p=0.17434457, net=-5.48%, hold=-9.45%
- Without initial 5m bar: 195/365 (53.42%), p=0.10448866, family p=0.31346598, net=-8.45%, hold=-9.45%
- Without final 5m bar: 196/365 (53.70%), p=0.08673055, family p=0.26019166, net=-7.06%, hold=-9.45%
The first and last bar are removed in separate fits. The three features summarize completed five-minute archive candles, not independently synchronized trades. Verify the daily and five-minute manifests.

**102 — Use volatility-regime asymmetric outcome weights** (`python3 signal_trials.py regime_weighted`).
- Matched unweighted logit: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-23.80%, hold=-9.45%
- Symmetric payoff weights: 169/365 (46.30%), p=0.92867188, family p=1.00000000, net=-41.63%, hold=-9.45%
- Regime-asymmetric payoff weights: 181/365 (49.59%), p=0.58290221, family p=1.00000000, net=-6.01%, hold=-9.45%
Outcome magnitudes are clipped to .25–3 times lagged RMS; favored directional outcomes get an additional 1.75 multiplier. Both standardization and logistic fitting use only weighted prior rows.

**103 — Test robust local-level state and innovation features** (`python3 signal_trials.py robust_level`).
- Matched rank-only logistic: 201/365 (55.07%), p=0.02968616, family p=0.02968616, net=-1.90%, hold=-9.45%
- Robust level and prior innovation: 207/365 (56.71%), p=0.00594318, family p=0.00594318, net=15.53%, hold=-9.45%
The clipped update uses realized returns through the previous day; both the level and previous innovation are transformed against the training empirical distribution. The matched control has the same 20-day warm-up.

**104 — Jointly model sign and magnitude then marginalize direction** (`python3 signal_trials.py multiclass`).
- Binary matched logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Marginalized sign-magnitude logistic: 192/365 (52.60%), p=0.17306097, family p=0.17306097, net=-7.47%, hold=-9.45%
The magnitude split is the median absolute return of each training prefix. The up probability sums the two positive-return classes; development targets and trading fees are unchanged.

Delayed execution of fixed rank-spline calls is distinct from adding a
full-day input lag: the former preserved the positive development return,
whereas the latter did not. The favorable matched-timing placebo cannot
supersede the earlier null that rebuilds and refits market paths.

**105 — Robust local-level stability** (`python3 signal_trials.py level_audit`).
- Matched rank-only 182/183: 190/365 (52.05%), p=0.23186603, family p=0.69559808, net=-19.39%, hold=-9.45%
- Robust level 182/183: 193/365 (52.88%), p=0.14757978, family p=0.44273935, net=-8.18%, hold=-9.45%
- Matched rank-only 73/73/73/73/73: 196/365 (53.70%), p=0.08673055, family p=0.26019166, net=-15.43%, hold=-9.45%
- Robust level 73/73/73/73/73: 200/365 (54.79%), p=0.03749517, family p=0.11248550, net=-5.62%, hold=-9.45%
- Matched rank-only 1d stale: 181/365 (49.59%), p=0.58290221, family p=1.00000000, net=-35.31%, hold=-9.45%
- Robust level 1d stale: 178/365 (48.77%), p=0.69963001, family p=1.00000000, net=-37.08%, hold=-9.45%
The model beat the matched control and holding in both alternate splits, but inverted that result with stale features. The frozen-date directional gates remain unmet.

No attempt in 97–105 qualified for shot 2. The best raw development
accuracy remains the retrospective 212/365 (58.08%) symbolic result
(search-adjusted p=1.0). The holdout remained sealed.

## Look-ahead audit and subsequent development

**106 — Look-ahead audit** (`python3 cutoff_audit.py`, after building the
original ledger with `python3 combiner.py build`). No development model
has qualified for a shot. The audit covered the three named leads
(calibrated ensemble, rank-spline and robust local-level) plus rank-only.
Reconstruction matched all 365 forecast dates for all 22 raw daily,
hourly and five-minute features, and both local-level state features.
Each reconstruction stopped before any bar belonging to the target
day. The local-level replay supplied a dummy target return; it did not
change the state emitted for that row. The daily labels match
close-to-close returns; the strategy marks are open-to-next-open, with
the final liquidation at the last close. The maximum gap between
previous close and target open was 0.064 bps; that is a price check,
not an availability check.

The rank-only, rank-spline and local-level fold replays truncated the
query tape at each of the 365 dates and replaced all validation labels
with dummy values. Probability outputs matched throughout. The ensemble
replayed every inner and outer panel for all ten experts and matched
the cached ledger. A first-day and mid-fold query truncation in each of
three outer folds matched both expert probabilities and calibration.
All fitting and calibration slices end before the corresponding test
fold; the sampled ensemble replay does not test every ensemble query
cutoff. The rebuilt results were:

- Rebuilt calibrated ensemble: 195/365 (53.42%), p=0.10448866, family p=0.10448866, net=23.35%, hold=-9.45%
- Replayed rank-spline: 200/365 (54.79%), p=0.03749517, family p=0.03749517, net=14.80%, hold=-9.45%
- Replayed robust local-level: 207/365 (56.71%), p=0.00594318, family p=0.00594318, net=15.53%, hold=-9.45%

No target-day look-ahead was detected in these checks. No model or
prior score needed correction; `campaign.py` only extracts the shared
feature builder so the cutoff can be tested. Binance event timestamps
and archival data do not show when the last bar or training label
actually reached a forecaster. The audit does not establish that a
signal using the just-completed candle could trade at the midnight
open. The one-day lag failures are sensitivity evidence, not proof
of leakage or of an executable edge. Shot 2 remained sealed.

**107 — Delay execution of frozen ensemble and local-level calls** (`python3 after_cutoff.py delayed`).
- Delay 0 min: ensemble +23.35%; robust level +15.53%; holding -9.45%.
- Delay 5 min: ensemble +25.61%; robust level +16.74%; holding -9.52%.
- Delay 15 min: ensemble +23.88%; robust level +15.92%; holding -9.41%.
- Delay 60 min: ensemble +25.16%; robust level +14.52%; holding -9.59%.
Both beat holding at the tested delayed marks; this is a price sensitivity test, not evidence of executable fills or input availability.

**108 — Purge recent training labels from the rank fold fits** (`python3 after_cutoff.py purged`).
- Rank-only, 1d training purge: 205/365 (56.16%), p=0.01057379, family p=0.06344276, net=5.48%, hold=-9.45%
- Rank-spline, 1d training purge: 199/365 (54.52%), p=0.04690360, family p=0.28142162, net=2.24%, hold=-9.45%
- Robust level, 1d training purge: 206/365 (56.44%), p=0.00796749, family p=0.04780496, net=16.06%, hold=-9.45%
- Rank-only, 7d training purge: 198/365 (54.25%), p=0.05811486, family p=0.34868913, net=-5.65%, hold=-9.45%
- Rank-spline, 7d training purge: 195/365 (53.42%), p=0.10448866, family p=0.62693197, net=0.02%, hold=-9.45%
- Robust level, 7d training purge: 205/365 (56.16%), p=0.01057379, family p=0.06344276, net=15.05%, hold=-9.45%
The fit no longer depends on the immediately preceding fold-boundary labels. Test features still use completed bars through their own cutoff; this does not reproduce a one-day feature lag.

**109 — Shrink signed run-age transitions** (`python3 after_cutoff.py ordinal_age`).
- Prior-sign transition: 186/365 (50.96%), p=0.37676453, family p=0.37676453, net=-32.98%, hold=-9.45%
- Shrunk sign run age: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-35.33%, hold=-9.45%
The run length uses completed signs only, clips at three, and shrinks toward the matching one-day sign rate.

**110 — Use the empirical scaled-return residual distribution** (`python3 after_cutoff.py basis_residual`).
- Scaled ridge sign: 171/365 (46.85%), p=0.89551134, family p=0.89551134, net=-47.64%, hold=-9.45%
- Empirical residual distribution sign: 166/365 (45.48%), p=0.96250483, family p=0.96250483, net=-54.68%, hold=-9.45%
The residual distribution uses the training prefix only. It is an empirical distribution plug-in, not a claim about out-of-sample interval calibration.

**111 — Whiten rank features with shrinkage covariance** (`python3 after_cutoff.py decorrelated`).
- Standardized rank logistic: 204/365 (55.89%), p=0.01389237, family p=0.01389237, net=-5.20%, hold=-9.45%
- Regularized whitened rank logistic: 204/365 (55.89%), p=0.01389237, family p=0.01389237, net=-5.56%, hold=-9.45%
The empirical marginal ranks and shrinkage covariance are fitted separately inside each training prefix.

**112 — Learn a simplex over three completed liquidity sessions** (`python3 after_cutoff.py liquidity`).
- Session simplex weights: [0.273 0.461 0.266]
- Session simplex weights: [0.12  0.283 0.597]
- Session simplex weights: [0.329 0.332 0.34 ]
- Equal session mixture: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-22.90%, hold=-9.45%
- Learned liquidity-session mixture: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-23.50%, hold=-9.45%
Weight learning reads only inner out-of-fold predictions and outcomes; the shared daily baseline features are present in all three expert fits.

**113 — Add causal signed serial persistence to rank logistic** (`python3 after_cutoff.py serial_state`).
- Rank-only same warm-up: 201/365 (55.07%), p=0.02968616, family p=0.02968616, net=-1.90%, hold=-9.45%
- Rank with signed serial persistence: 193/365 (52.88%), p=0.14757978, family p=0.14757978, net=-19.78%, hold=-9.45%
The serial statistic ends with the latest completed return and uses the identical warm-up in both fits.

No attempt in 106–113 met the shot-2 gates. The holdout remained
sealed. The best raw development accuracy is still the retrospective
symbolic score (212/365, 58.08%, search-adjusted p=1.0).

## Execution realism, uncertainty and additional models

**114 — Stress delayed fills with adverse slippage** (`python3 queue_studies.py adverse`).
- 05-minute unpenalized holding: -9.52%.
- Ensemble, 0 bps slippage: +25.61%.
- Ensemble, 10 bps slippage: +20.20%.
- Ensemble, 25 bps slippage: +12.51%.
- Ensemble, 50 bps slippage: +0.75%.
- Rank-spline, 0 bps slippage: +13.82%.
- Rank-spline, 10 bps slippage: -2.43%.
- Rank-spline, 25 bps slippage: -22.59%.
- Rank-spline, 50 bps slippage: -47.40%.
- Robust level, 0 bps slippage: +16.74%.
- Robust level, 10 bps slippage: -2.11%.
- Robust level, 25 bps slippage: -24.86%.
- Robust level, 50 bps slippage: -51.68%.
The hypothetical haircut is charged on every position change, including terminal liquidation, in addition to the prompt fee. Holding is unpenalized.

**115 — Condition the sign-run reversal hazard on turnover** (`python3 queue_studies.py hazard`).
- Age-only transition: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-40.03%, hold=-9.45%
- Age and turnover shock: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-45.85%, hold=-9.45%
The volume shock uses the prior completed candle and the split uses its training-only median.

**116 — Score sign from a joint downside-risk classifier** (`python3 queue_studies.py joint_risk`).
- Rank-only sign: 204/365 (55.89%), p=0.01389237, family p=0.01389237, net=-5.20%, hold=-9.45%
- Joint downside-risk/sign marginal: 198/365 (54.25%), p=0.05811486, family p=0.05811486, net=-2.08%, hold=-9.45%
The target-day low assigns training labels only. Risk is a downside proxy, not observed liquidations.

**117 — Condition asymmetric-volatility residual forecasts on state** (`python3 queue_studies.py asym_residual`).
- Pooled asymmetric residual forecast: 173/365 (47.40%), p=0.85242022, family p=0.85242022, net=-50.63%, hold=-9.45%
- Two-state asymmetric residual forecast: 174/365 (47.67%), p=0.82693903, family p=0.82693903, net=-50.10%, hold=-9.45%
The variance is emitted before the returned outcome, and negative squared returns receive twice the weight of positive ones.

**118 — Apply paired block inference to the audited lead tapes** (`python3 queue_studies.py paired_blocks`).
- Ensemble, 7d blocks: accuracy -2.47 pp [-11.23, +7.12]; relative log wealth +0.309 [-0.023, +0.731].
- Rank-spline, 7d blocks: accuracy -1.10 pp [-8.22, +6.30]; relative log wealth +0.237 [-0.342, +0.877].
- Robust level, 7d blocks: accuracy +0.82 pp [-2.19, +4.00]; relative log wealth +0.244 [-0.468, +0.955].
- Ensemble, 28d blocks: accuracy -2.47 pp [-9.86, +5.09]; relative log wealth +0.309 [+0.014, +0.762].
- Rank-spline, 28d blocks: accuracy -1.10 pp [-7.01, +4.82]; relative log wealth +0.237 [-0.361, +0.821].
- Robust level, 28d blocks: accuracy +0.82 pp [-2.19, +3.56]; relative log wealth +0.244 [-0.335, +0.894].
The 12 simultaneous intervals condition on previously selected pipelines. They do not adjust for the campaign-wide search.

**119 — Rotate nested experts with a covariance penalty** (`python3 queue_studies.py rotation`).
- Expert weights: [0.    0.    0.    0.    0.    0.226 0.    0.026 0.642 0.106]
- Expert weights: [0.038 0.262 0.    0.    0.05  0.    0.    0.    0.65  0.   ]
- Expert weights: [0.    0.425 0.    0.    0.    0.    0.247 0.    0.328 0.   ]
- Frozen calibrated ensemble: 195/365 (53.42%), p=0.10448866, family p=0.10448866, net=23.35%, hold=-9.45%
- Frozen calibrated ensemble Brier=0.249974.
- Covariance-weighted calibrated ensemble: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-13.59%, hold=-9.45%
- Covariance-weighted calibrated ensemble Brier=0.250802.
Both weighting and calibration use inner out-of-fold probabilities and past outcomes. Weights follow the expert order in combiner.py.

**120 — Refit robust level every 21 days with a training buffer** (`python3 queue_studies.py frequent`).
- Original 1d training purge, Rank-only: 205/365 (56.16%), p=0.01057379, family p=0.02114759, net=5.48%, hold=-9.45%
- Original 1d training purge, Robust level: 206/365 (56.44%), p=0.00796749, family p=0.01593499, net=16.06%, hold=-9.45%
- 21d refit with 1d training purge, Rank-only: 198/365 (54.25%), p=0.05811486, family p=0.11622971, net=-16.59%, hold=-9.45%
- 21d refit with 1d training purge, Robust level: 199/365 (54.52%), p=0.04690360, family p=0.09380721, net=-13.54%, hold=-9.45%
Both schedules omit the last pre-fit training row. Test features still use completed data at the forecast cutoff.

**121 — Fit a fixed rank random-feature approximation** (`python3 queue_studies.py fourier`).
- Matched rank-only logistic: 204/365 (55.89%), p=0.01389237, family p=0.01389237, net=-5.20%, hold=-9.45%
- Rank and random Fourier features: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-15.75%, hold=-9.45%
Ranks and scales are training-only. Frequencies are fixed, not searched, and the nonlinear columns have stronger effective shrinkage.

No result in attempts 114–121 qualified for shot 2. The previous audit
detected no target-day look-ahead in the tested pipelines but did not
verify publication or fill timing. The best raw development accuracy
remains 212/365 (58.08%, search-adjusted p=1.0); the holdout stayed sealed.

## New representations and model families

**122 — Measure directional excursions in completed hourly paths** (`python3 new_directions.py excursions`).
- Daily and hourly summaries: 174/365 (47.67%), p=0.82693903, family p=0.82693903, net=-34.13%, hold=-9.45%
- Completed path excursions: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-21.45%, hold=-9.45%
Each day supplies peak-to-trough drawdown, trough-to-peak run-up, and the order and timing of the extrema. The control has the same daily and hourly archive inputs.

**123 — Rank each completed eight-hour session against its own history** (`python3 new_directions.py session_relative`).
- Daily and raw 8h returns: 189/365 (51.78%), p=0.26499499, family p=0.26499499, net=-18.33%, hold=-9.45%
- Relative ranks of 8h sessions: 173/365 (47.40%), p=0.85242022, family p=0.85242022, net=-43.08%, hold=-9.45%
Each return is compared to the previous 28 observations of the same UTC session, not to the same day's other sessions.

**124 — Compare volume-time and clock-time path increments** (`python3 new_directions.py clocks`).
- Equal clock-time increments: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-25.59%, hold=-9.45%
- Equal quote-volume increments: 178/365 (48.77%), p=0.69963001, family p=0.69963001, net=-40.34%, hold=-9.45%
Both representations use sixteen increments and end at the same completed daily close. The volume-time representation interpolates within five-minute aggregates; it does not reconstruct exact trades.

**125 — Forecast from a rolling seven-asset correlation graph** (`python3 new_directions.py network`).
- Daily plus alt breadth: 190/365 (52.05%), p=0.23186603, family p=0.23186603, net=-21.14%, hold=-9.45%
- Rolling correlation network: 176/365 (48.22%), p=0.76813397, family p=0.76813397, net=-31.42%, hold=-9.45%
The first invocation stopped before scoring: breadth already included calendar padding. The corrected code pads only the graph. Both fits start on the same warmed dates and use BTC, ETH, BNB, ADA, DOGE, SOL and XRP data.

**126 — Update the full directional classifier online** (`python3 new_directions.py bayesian`).
- Frozen daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Online diagonal Gaussian logistic: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-30.09%, hold=-9.45%
Each day's label is used only after issuing that day's forecast. The scaler stays frozen within folds; immediate close availability remains unverified.

**127 — Combine conditional return expectiles for daily direction** (`python3 new_directions.py expectiles`).
- Central conditional expectile: 169/365 (46.30%), p=0.92867188, family p=0.92867188, net=-47.33%, hold=-9.45%
- Three-expectile directional blend: 175/365 (47.95%), p=0.79882186, family p=0.79882186, net=-45.71%, hold=-9.45%
Expectiles are asymmetric least-squares estimates, not quantiles or sign probabilities. Target returns are scaled only by earlier observations.

**128 — Forecast from autoregressive taker-flow innovations** (`python3 new_directions.py flow_innovations`).
- Daily features, matched warm-up: 192/365 (52.60%), p=0.17306097, family p=0.17306097, net=-16.59%, hold=-9.45%
- Daily plus flow innovations: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-13.99%, hold=-9.45%
A fold-local ridge estimates the completed daily and seven-day imbalances from three preceding rows. Its residuals augment the original features.

**129 — Compare pooled and class-specific covariance discrimination** (`python3 new_directions.py discriminants`).
- Pooled shrinkage discriminant: 188/365 (51.51%), p=0.30036999, family p=0.30036999, net=-17.89%, hold=-9.45%
- Classwise shrinkage discriminant: 186/365 (50.96%), p=0.37676453, family p=0.37676453, net=-19.62%, hold=-9.45%
Both use a common training-only scaler and 25% identity shrinkage. The classwise variant replaces 25 percentage points of pooled covariance with class-specific covariance.

No candidate in 122–129 qualified for shot 2. The previous cutoff audit
did not verify publication or fill latency; none of these development
results change that. The best raw development accuracy remains the
retrospective 212/365 (58.08%, search-adjusted p=1.0). The holdout
remained sealed.

## Conditional representations, robust objectives and cross-asset transfer

**130 — Rank completed sessions within volatility quintiles** (`python3 next_frontiers.py conditional_sessions`).
- Unconditional session ranks: 178/365 (48.77%), p=0.69963001, family p=0.69963001, net=-26.50%, hold=-9.45%
- Volatility-quintile session ranks: 176/365 (48.22%), p=0.76813397, family p=0.76813397, net=-33.27%, hold=-9.45%
Both models use the same 120-session lookback and warmed dates. Only the reference sample used to map each completed return to a rank changes.

**131 — Use signed partial-correlation residual flows** (`python3 next_frontiers.py partial_network`).
- Daily plus alt breadth: 190/365 (52.05%), p=0.23186603, family p=0.23186603, net=-21.14%, hold=-9.45%
- Signed partial-correlation residual flows: 185/365 (50.68%), p=0.41709779, family p=0.41709779, net=-23.73%, hold=-9.45%
The BTC residual subtracts signed neighbor imbalance from BTC imbalance scaled by the sum of absolute edge weights. The graph uses only completed returns and the matched control uses ordinary alt breadth.

**132 — Measure half-day reversal persistence** (`python3 next_frontiers.py reversals`).
- Half-day path geometry: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-10.42%, hold=-9.45%
- Half-day reversal persistence: 180/365 (49.32%), p=0.62323547, family p=0.62323547, net=-17.72%, hold=-9.45%
Both models see the same completed half-day returns, run-up and drawdown; the extra measurements are fractions of the 12 hourly observations satisfying the post-extreme midpoint conditions.

**133 — Fit a jointly monotone conditional expectile surface** (`python3 next_frontiers.py expectile_surface`).
- Independent expectile blend: 175/365 (47.95%), p=0.79882186, family p=0.79882186, net=-45.71%, hold=-9.45%
- Monotone expectile blend: 176/365 (48.22%), p=0.76813397, family p=0.76813397, net=-43.88%, hold=-9.45%
- Joint expectile crossings: 0/365.
The softplus offsets enforce within-row ordering, including on test predictions. This prevents crossing but does not by itself improve directional forecasts.

**134 — Fit logistic against smooth worst-group loss** (`python3 next_frontiers.py worst_group`).
- Standard daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Smooth worst-group daily logistic: 194/365 (53.15%), p=0.12473913, family p=0.12473913, net=-6.88%, hold=-9.45%
The four groups are defined by training-only range and turnover medians. The smooth maximum weights groups by their current fit loss, not by target-day trading payoffs.

**135 — Train a ridge model on a smoothed spectral sign target** (`python3 next_frontiers.py spectral_response`).
- Direct ridge sign: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-25.47%, hold=-9.45%
- Fejer-smoothed spectral sign proxy: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-5.89%, hold=-9.45%
The sign proxy is an odd bounded function of returns normalized by the preceding 20-day RMS; regression remains on the same daily features.

**136 — Add hourly buy and sell volume concentration** (`python3 next_frontiers.py concentration`).
- Daily plus ordinary hourly features: 174/365 (47.67%), p=0.82693903, family p=0.82693903, net=-34.13%, hold=-9.45%
- Daily plus hourly volume concentration: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-24.10%, hold=-9.45%
All shares use the previous completed day. The volume-return alignment measures within-day return weighted by excess hourly volume share over uniform.

**137 — Shrink BTC flow and sign states toward altcoin rates** (`python3 next_frontiers.py transferred_states`).
- BTC-only flow and sign states: 181/365 (49.59%), p=0.58290221, family p=0.58290221, net=-29.32%, hold=-9.45%
- Altcoin-shrunk flow and sign states: 179/365 (49.04%), p=0.66226765, family p=0.66226765, net=-28.93%, hold=-9.45%
Pooled parent rates include only past outcomes of the six alternate assets; the common evaluation remains the original BTC dates and fee schedule.

Attempts 130–137 produced no candidate for shot 2. The fixed holdout remained
sealed and the highest raw development accuracy remains the retrospective
symbolic 212/365 (58.08%, search-adjusted p=1.0). Publication and fill timing
were not re-audited.

## Conditional distributions and new intraday representations

**138 — Rank sessions with continuous volatility conditioning** (`python3 fresh_signals.py smooth_sessions`).
- Unconditional 120-session ranks: 178/365 (48.77%), p=0.69963001, family p=0.69963001, net=-26.50%, hold=-9.45%
- Kernel-weighted session ranks: 176/365 (48.22%), p=0.76813397, family p=0.76813397, net=-33.21%, hold=-9.45%
The Gaussian weights compare realized log variance only to earlier completed observations of the same UTC session.

**139 — Estimate directional mass from a discrete return distribution** (`python3 fresh_signals.py knot_distribution`).
- Matched binary logistic: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-23.80%, hold=-9.45%
- Matched binary logistic Brier=0.255598.
- Discrete distribution up probability: 181/365 (49.59%), p=0.58290221, family p=0.58290221, net=-24.97%, hold=-9.45%
- Discrete distribution up probability Brier=0.256243.
The training-only cut at zero makes every bin entirely positive or nonpositive. Both fits use the same features and volatility-scaling warm-up.

**140 — Measure reversal speed in volume time** (`python3 fresh_signals.py recovery_speed`).
- Reversal speed in clock time: 167/365 (45.75%), p=0.95309640, family p=0.95309640, net=-33.58%, hold=-9.45%
- Reversal speed in volume time: 169/365 (46.30%), p=0.92867188, family p=0.92867188, net=-42.89%, hold=-9.45%
Both representations use the same observed hourly crossing index. Only the elapsed-time coordinate differs; this does not infer crossings between archive observations.

**141 — Weight asset transition priors by past sign agreement** (`python3 fresh_signals.py asset_relevance`).
- Relevance weights: [0.192 0.152 0.171 0.187 0.167 0.132]
- Relevance weights: [0.192 0.146 0.17  0.196 0.162 0.134]
- Relevance weights: [0.181 0.16  0.176 0.179 0.162 0.142]
- Uniform transfer prior: 179/365 (49.04%), p=0.66226765, family p=0.66226765, net=-28.93%, hold=-9.45%
- Relevance-weighted transfer prior: 179/365 (49.04%), p=0.66226765, family p=0.66226765, net=-28.93%, hold=-9.45%
The weights are printed in ETH, BNB, ADA, DOGE, SOL and XRP order. Weighted counts maintain the same total as the equal-weight pool.

**142 — Add signed realized semivariance term structure** (`python3 fresh_signals.py semivariance`).
- Total realized-variance term structure: 186/365 (50.96%), p=0.37676453, family p=0.37676453, net=-16.51%, hold=-9.45%
- Downside-upside semivariance ratios: 178/365 (48.77%), p=0.69963001, family p=0.69963001, net=-20.84%, hold=-9.45%
Both variants include total realized variance over one, seven and 28 completed days. The augmentation contributes only the directional variance ratios.

**143 — Train with fold-local random feature corruption** (`python3 fresh_signals.py corruption`).
- Exact training replicas: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- 20% masked training replicas: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-31.07%, hold=-9.45%
Each copy keeps the same training labels. Only the augmented model masks standardized columns during fit; both predict on unmasked rows.

**144 — Estimate asymmetric intraday price-impact slopes** (`python3 fresh_signals.py sign_impact`).
- Daily plus pooled stabilized impact: 192/365 (52.60%), p=0.17306097, family p=0.17306097, net=-22.79%, hold=-9.45%
- Daily plus asymmetric stabilized impact: 188/365 (51.51%), p=0.30036999, family p=0.30036999, net=-20.42%, hold=-9.45%
The slopes use hourly signed quote-flow normalized by completed daily volume. They measure price/flow association, not causal impact.

**145 — Tilt directional odds by conditional return magnitude** (`python3 fresh_signals.py payoff_balance`).
- Unadjusted daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Magnitude-adjusted directional calls: 175/365 (47.95%), p=0.79882186, family p=0.79882186, net=-25.06%, hold=-9.45%
The magnitude models use training-only winsorization of log absolute returns. This is a payoff-motivated directional score, not a probability calibration.

No model in 138–145 qualified for shot 2. The fixed holdout remained
sealed. The highest raw development accuracy remains the earlier
retrospective symbolic 212/365 (58.08%, search-adjusted p=1.0).
Publication and fill timing were not re-audited.

## A larger search and alternative target representations

**146 — Nested ridge search and selector-replay null** (`python3 nested_bank.py`).
The 4,096 rules cross eight feature packs, four lag sets, four transforms,
eight penalties and four training responses. A shared eigensolve per
design and fold reuses the feature matrix across penalties, responses
and 199 joint circular shifts. Each shifted dataset refits the models
and repeats nested selection. The fixed-bank accuracy maximum is
retrospective; only the nested policy is evaluated as a forecast.
- Completed outer fold 1: selected ('micro', (0, 1, 3), 'signed_sqrt', 0.002, 'return').
- Completed outer fold 2: selected ('hourly', (0,), 'winsor', 0.002, 'tanh-scaled').
- Completed outer fold 3: selected ('returns', (0, 1, 3), 'signed_sqrt', 0.3, 'sign').
- 4096 candidates, 199 joint circular shifts, three full nested folds.
- Retrospective winner: ('candle_flow', (0,), 'winsor', 0.002, 'sign').
- Nested selected directions: 171/365 (46.85%), p=0.89551134, family p=0.89551134, net=-43.56%, hold=-9.45%
- Fixed-bank maximum hits: observed=196; 196/199 null exceedances; p=0.9850; family p=1.0000.
- Nested hits: observed=171; 176/199 null exceedances; p=0.8850; family p=1.0000.
- Nested relative log wealth: observed=-0.472615; 70/199 null exceedances; p=0.3550; family p=1.0000.
The null shifts the return and execution tapes together. It preserves
serial order up to the circular seam and assumes comparable shifts
conditional on the realized features; it does not regenerate feature
paths, correct across the entire campaign or prove exchangeability.
The result did not meet the exploratory or shot gates.

**147 — Marginalize terminal sign from half-day trajectory classes** (`python3 path_representations.py half_day`).
- Matched direct logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Half-day path-class marginal sign: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-14.22%, hold=-9.45%
The composite training label records the noon and subsequent movements plus the exact terminal sign. Impossible combinations are naturally absent; all forecast inputs are prior-day daily features.

**148 — Classify first-passage outcomes to forecast terminal sign** (`python3 path_representations.py passage`).
- Matched direct logistic: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-23.80%, hold=-9.45%
- First-passage marginal sign: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-22.06%, hold=-9.45%
Upper and lower barriers use the 20-day trailing RMS known before the target day. Touches are evaluated at archived hourly closes, not on the unobserved continuous path.

**149 — Propagate an hourly return-state process to the daily close** (`python3 path_representations.py hourly_markov`).
- Daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Hour-conditioned Markov endpoint: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-9.90%, hold=-9.45%
Hour-specific transition matrices and representative jumps are learned only on the training prefix. The only query input is the previous day's final hourly state; the endpoint uses the original daily sign.

**150 — Reconstruct a six-segment next-day price trajectory** (`python3 path_representations.py trajectory_basis`).
- Direct endpoint ridge: 173/365 (47.40%), p=0.85242022, family p=0.85242022, net=-36.22%, hold=-9.45%
- Reconstructed trajectory sign: 179/365 (49.04%), p=0.66226765, family p=0.66226765, net=-12.88%, hold=-9.45%
The components are learned from training paths, and all six increments sum to the official close-to-close target. Only the first three components are predicted.

**151 — Forecast with transport distances between completed paths** (`python3 path_representations.py transport`).
- Euclidean trajectory neighbors: 189/365 (51.78%), p=0.26499499, family p=0.26499499, net=-22.95%, hold=-9.45%
- Transport path-activity neighbors: 181/365 (49.59%), p=0.58290221, family p=0.58290221, net=-42.78%, hold=-9.45%
Distances see the completed prior day, not the target path. The activity component measures the movement of normalized absolute return mass across fixed hourly locations.

**152 — Share a directional classifier across return thresholds** (`python3 path_representations.py pooled_thresholds`).
- Matched binary logistic: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-23.80%, hold=-9.45%
- Matched binary logistic Brier=0.255598.
- Pooled threshold-response logistic: 179/365 (49.04%), p=0.66226765, family p=0.66226765, net=-15.37%, hold=-9.45%
- Pooled threshold-response logistic Brier=0.253095.
Training uses five binary comparisons per day; the forecast evaluates the shared model only at zero. Both controls use the same 20-day warm-up.

**153 — Forecast absolute BTC direction through market-relative classes** (`python3 path_representations.py market_relative`).
- Matched direct logistic: 189/365 (51.78%), p=0.26499499, family p=0.26499499, net=-27.34%, hold=-9.45%
- Relative-market state marginal sign: 187/365 (51.23%), p=0.33773235, family p=0.33773235, net=-20.66%, hold=-9.45%
BTC relative performance versus the equal ETH/BNB return is an auxiliary training outcome. The absolute BTC sign and trading costs remain unchanged.

No attempt in 146–153 qualified for shot 2. The original holdout stayed
sealed. The best raw development accuracy remains the earlier retrospective
symbolic result of 212/365 (58.08%, search-adjusted p=1.0). Publication
and fill latency were not re-audited.

## Joint outcome forecasts and execution bounds

**154 — Integrate first-passage duration and direction** (`python3 joint_forecasts.py survival`).
- Matched daily logistic: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-23.80%, hold=-9.45%
- First-passage duration mixture: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-17.95%, hold=-9.45%
Only training outcomes reveal when the barrier was touched. At forecast time, the model averages over the seven possible cells; conditional probabilities shrink toward daily logistic with 40 pseudo-observations.

**155 — Learn an endpoint-weighted trajectory basis** (`python3 joint_forecasts.py reduced_rank`).
- Direct endpoint ridge: 173/365 (47.40%), p=0.85242022, family p=0.85242022, net=-36.22%, hold=-9.45%
- Unconditional trajectory PCA: 179/365 (49.04%), p=0.66226765, family p=0.66226765, net=-12.88%, hold=-9.45%
- Endpoint-weighted reduced rank: 173/365 (47.40%), p=0.85242022, family p=0.85242022, net=-35.08%, hold=-9.45%
Each training trajectory is fit from completed daily features before estimating the supervised basis. The six four-hour increments were checked against the exact daily target.

**156 — Convolve quantile emissions through the hourly process** (`python3 joint_forecasts.py emissions`).
- Median-emission Markov: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-9.90%, hold=-9.45%
- Quantile-emission Markov: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-9.90%, hold=-9.45%
Only the within-state emissions change; the prior-day query state, hour-specific transitions and 2-bp grid are the same in both models.

**157 — Reconcile structural path-class probability margins** (`python3 joint_forecasts.py coherence`).
- Uncorrected joint-class sign: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-14.22%, hold=-9.45%
- Uncorrected joint-class sign: Brier=0.255226; mean margin error=0.005925.
- Coherent joint-class sign: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-17.15%, hold=-9.45%
- Coherent joint-class sign: Brier=0.255524; mean margin error=0.000000.
The adjustment targets the two independently forecast intermediate signs. It preserves the support of the fitted joint model and does not constrain the outcome being scored. The first run failed only when aggregating unequal-length fold diagnostics; concatenating them fixed reporting without changing any forecasts.

**158 — Estimate an ordered distribution with continuation hazards** (`python3 joint_forecasts.py continuation`).
- Nominal return-bin multinomial: 185/365 (50.68%), p=0.41709779, family p=0.41709779, net=-20.99%, hold=-9.45%
- Nominal return-bin multinomial: multiclass log loss=1.582795.
- Continuation-ratio return bins: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-23.73%, hold=-9.45%
- Continuation-ratio return bins: multiclass log loss=1.578461.
Cutpoints and all conditional models are fold-local. The zero cutpoint preserves the exact BTC sign classification.

**159 — Predict from a prequential mixture of sign suffixes** (`python3 identification.py suffix`).
- Unconditional online: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-9.90%, hold=-9.45%
- Order-one online: 186/365 (50.96%), p=0.37676453, family p=0.37676453, net=-32.98%, hold=-9.45%
- Universal suffix mixture: 184/365 (50.41%), p=0.45832238, family p=0.45832238, net=-30.70%, hold=-9.45%
Each context expert and its evidence weight see outcomes only after scoring that day. Higher-order experts use zero padding at the beginning of the training tape.

**160 — Bound strategy performance by first-bar OHLC** (`python3 identification.py bounds`).
- Frozen daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Daily opening marks in first five-minute range: 365/365.
- Strategy return bounds: [-28.25%, -1.48%].
- Holding return bounds: [-9.52%, -9.40%].
- Relative wealth bounds: [-20.80%, 8.89%].
These are sharp bounds under independent daily marks anywhere within each first-bar interval, shared by both policies, with a fixed final close. They do not model fill probability, liquidity, or data-publication latency.

**161 — Train a directional ranker on opposite-sign day pairs** (`python3 identification.py paired_rank`).
- Daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Paired-day ranker: 186/365 (50.96%), p=0.37676453, family p=0.37676453, net=-20.72%, hold=-9.45%
Pair orientation uses only training outcomes; no paired future observation is needed at prediction time. The fitted intercept makes mean training probability match the training sign rate.

None of 154–161 qualified for shot 2. The holdout stayed sealed, and the
earlier retrospective symbolic result of 212/365 (58.08%, search-adjusted
p=1.0) remains the raw accuracy maximum. The fill bounds use archived
prices and do not establish publication timing or actual execution.
Reproduce with the commands above after verifying `SHA256SUMS`,
`SHA256SUMS-hourly`, and `SHA256SUMS-micro`.

## Forecast transport, replay, and limits

**162 — Replay directional predictions in fixed point** (`python3 replay_tools.py precision`).
- Float reference: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Float reference: Brier=0.255498; changed calls=0.
- 2 fractional bits: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-39.05%, hold=-9.45%
- 2 fractional bits: Brier=0.262388; changed calls=79.
- 4 fractional bits: 189/365 (51.78%), p=0.26499499, family p=0.26499499, net=-15.40%, hold=-9.45%
- 4 fractional bits: Brier=0.256326; changed calls=28.
- 8 fractional bits: 190/365 (52.05%), p=0.23186603, family p=0.23186603, net=-18.03%, hold=-9.45%
- 8 fractional bits: Brier=0.255569; changed calls=1.
The logit intercept, training, standardization and final sigmoid stay floating point. This isolates rounding in the query vector and coefficients rather than simulating an integer-only product.

**163 — Separate common-clock from independent execution bounds** (`python3 replay_tools.py latency`).
- Common-clock relative wealth: [-7.90%, 0.67%].
- Common-clock extrema at minutes 0 and 55.
- Independent-day relative wealth: [-39.50%, 56.97%].
The grid uses the same twelve five-minute opening marks for both cases and a fixed final close. Independent timing gives each day its own offset, shared by the strategy and holding; neither range is a live fill guarantee.

**164 — Mix BTC forecasts using calendar-cohort transfer error** (`python3 replay_tools.py cohort_transfer`).
- Pooled daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Cross-cohort weighted logistic: 194/365 (53.15%), p=0.12473913, family p=0.12473913, net=-6.14%, hold=-9.45%
The outer query month does not enter the mixture. Each calibration weight only uses out-of-cohort predictions inside the outer training prefix.

**165 — Measure predictable sequential fair-sign evidence** (`python3 replay_tools.py evidence`).
- Conditional fair-sign e-process: terminal e=0.340255; peak e=3.038331 on day 169; crossed 20=False.
The equal-capital mixture uses one-quarter, one-half, and full probability-implied stakes. Its null is conditional fairness given all previous information, stronger than a marginal 50% sign rate; the statistic is not corrected for retrospective campaign selection.

**166 — Transfer from non-midnight rolling 24-hour targets** (`python3 transport_objectives.py rolling_transfer`).
- Fold training counts: midnight=677, rolling=2705.
- Fold training counts: midnight=799, rolling=3193.
- Fold training counts: midnight=921, rolling=3681.
- Midnight-only training: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-33.26%, hold=-9.45%
- Rolling 24-hour training: 170/365 (46.58%), p=0.91326945, family p=0.91326945, net=-28.17%, hold=-9.45%
The midnight rows matched the official daily label numerically. Rolling labels overlap inside training and are not independent; all are complete by the fold boundary. The first run failed before fitting because the sliding-window axis was not specified; declaring the time axis fixed it.

**167 — Learn daily retrieval geometry from temporal adjacency** (`python3 transport_objectives.py adjacent_metric`).
- Unweighted daily neighbors: 193/365 (52.88%), p=0.14757978, family p=0.14757978, net=-10.15%, hold=-9.45%
- Adjacency-trained diagonal metric: 192/365 (52.60%), p=0.17306097, family p=0.17306097, net=8.81%, hold=-9.45%
The metric uses no sign labels during training. Historical neighbors vote on the official endpoint sign, and each query uses the feature vector at the forecast cutoff.

**168 — Transport a shifted-close predictor to the official target** (`python3 transport_objectives.py shifted_supervision`).
- Proxy and official labels disagree on 47 of 1042 eligible rows.
- Official label logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Raw shifted label forecast: 180/365 (49.32%), p=0.62323547, family p=0.62323547, net=-24.00%, hold=-9.45%
- Transition-corrected shifted label: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-21.36%, hold=-9.45%
The correction assumes proxy errors are independent of covariates given the proxy sign. The scoring target remains the official midnight close.

**169 — Compute a fee-aware hindsight accuracy and wealth frontier** (`python3 transport_objectives.py frontier`).
- Unconstrained oracle return: +1090.43%; log wealth=2.476895.
- At least 60% correct return: +1090.43%; log wealth=2.476895.
- All directions correct return: +1036.34%; log wealth=2.430394.
- Buy-and-hold return: -9.45%; log wealth=-0.099296.
- Unconstrained optimal hit count: 342/365; hit count at constrained optimum: 342/365.
The dynamic program conditions on future outcomes and prices. Its frontier is an oracle upper envelope, not a forecast or evidence of a realizable edge.

No attempt in 162–169 qualified for shot 2; the original holdout stayed
sealed. The raw development maximum is still the earlier retrospective
symbolic 212/365 (58.08%, search-adjusted p=1.0). Timing replay does not
establish publication latency or actual order execution. Use the commands
above after verifying `SHA256SUMS`, `SHA256SUMS-hourly` and
`SHA256SUMS-micro`.

## Gold and stablecoin pricing archives; structural diagnostics

**170 — Tokenized-gold spot returns and flow.** Run `python3 new_archives.py fetch PAXGUSDT`,
`sha256sum -c SHA256SUMS-PAXGUSDT`, and `python3 new_archives.py gold`.
- Matched daily logistic: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-30.08%, hold=-9.45%
- Tokenized gold spot: 171/365 (46.85%), p=0.89551134, family p=0.89551134, net=-37.52%, hold=-9.45%
PAXG is a gold-denominated token traded on Binance, not an independent spot-gold reference.
The new predictors use data ending at least one complete UTC day before forecast midnight.
The archive does not establish historical publication latency; this is development-only.

**171 — USDC/USDT peg dislocation and flow.** Run `python3 new_archives.py fetch USDCUSDT`,
`sha256sum -c SHA256SUMS-USDCUSDT`, and `python3 new_archives.py peg`.
- Matched daily logistic: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-30.08%, hold=-9.45%
- USDC/USDT peg dislocation: 175/365 (47.95%), p=0.79882186, family p=0.79882186, net=-29.76%, hold=-9.45%
This is the relative USDC/USDT exchange rate, not a measured peg to fiat USD.

**172 — Same-venue stablecoin triangle.** Run `python3 new_archives.py fetch BTCUSDC`,
`sha256sum -c SHA256SUMS-BTCUSDC SHA256SUMS-USDCUSDT SHA256SUMS`, and
`python3 new_archives.py triangle`.
- Matched daily logistic: 177/365 (48.49%), p=0.73500501, family p=1.00000000, net=-30.08%, hold=-9.45%
- Unconverted quote premium: 176/365 (48.22%), p=0.76813397, family p=1.00000000, net=-35.50%, hold=-9.45%
- Quote-converted triangle premium: 175/365 (47.95%), p=0.79882186, family p=1.00000000, net=-29.23%, hold=-9.45%
The conversion adds log(USDC/USDT) to the raw BTC log-price difference.
The daily closing marks need not be simultaneous executable quotes.

**173 — Measure exact sign revision distance between forecasts** (`python3 structural_tools.py revisions`).
- Revision: Unweighted neighbors over Daily logistic; hit lead=2; erase with 1; reverse with 2.
- Revision: Adjacency neighbors over Daily logistic; hit lead=1; erase with 1; reverse with 1.
- Revision: Unweighted neighbors over Adjacency neighbors; hit lead=1; erase with 1; reverse with 1.
A revision on a disagreement formerly favoring the leader cuts its hit lead by two; other revisions cannot do better. Applying the selected changes verifies each certificate. This does not claim the official labels were wrong.

**174 — Measure sequential evidence beyond unknown sign persistence** (`python3 structural_tools.py persistence`).
- Composite Markov evidence: terminal=0.014190; peak=2.733856 at day 169; crossed 20=False.
For each fixed first-order binary Markov null, the likelihood ratio with the prefix-maximized denominator is no larger at any time than the ratio using that null's true parameters. This comparison conditions on the first observed prior sign and is not adjusted for retrospective campaign selection.

**175 — Transport daily sign odds using unlabeled prior shift** (`python3 structural_tools.py prior_shift`).
- Unadjusted probabilities: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Unadjusted probabilities: Brier=0.255498.
- Transported class prior: 176/365 (48.22%), p=0.76813397, family p=0.76813397, net=-7.43%, hold=-9.45%
- Transported class prior: Brier=0.362266.
The update sees no target outcomes from the recent window. The first 60 replay windows in each fold include some in-sample feature scores; the experiment assumes stable class-conditional score distributions and does not establish that assumption.

**176 — Enforce mirror symmetry in daily candle inference** (`python3 structural_tools.py mirror`).
- Matched daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Mirror-constrained candle model: 188/365 (51.51%), p=0.30036999, family p=0.30036999, net=-18.03%, hold=-9.45%
The constraint negates price direction and taker-flow direction but leaves range and volume unchanged. This is a reflection in feature space, not a claim that the exchange produces literal mirror paths.

**177 — Decompose the adjacency strategy gain by exact Shapley attribution** (`python3 structural_tools.py attribution`).
- Shapley attribution: changed days=157; log wealth difference=+0.266004; price moves=+0.120822; turnover=+0.145182.
- Shapley concentration: five largest days=13.95% of absolute contributions.
Only adjacent decisions share a turnover term, so averaging their two switch orders recovers the exact all-order credit. The calculation explains development-period wealth, not forecasting or fill reliability.

No attempt in 170–177 qualified for shot 2. The fixed holdout stayed
sealed. The best development accuracy remains the earlier retrospective
symbolic 212/365 (58.08%, search-adjusted p=1.0). The three new keyless
Binance Vision panels come from the existing spot dataset terms; the
files are not committed. Historical publication and fill times remain
unverified. Reproduce the structural diagnostics after verifying
`SHA256SUMS`; the archive comparisons additionally use the manifests
listed with each command.

## Market participation, mark sensitivity and target reframing

**178 — Coin-margined inverse perpetual participation.** Run
`python3 participation.py fetch-inverse`, `sha256sum -c SHA256SUMS-inverse`,
then `python3 participation.py inverse`.
- Matched daily logistic: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-30.08%, hold=-9.45%
- Coin-margined participation: 178/365 (48.77%), p=0.69963001, family p=0.69963001, net=-30.84%, hold=-9.45%
The Binance Vision BTCUSD_PERP archive reports volume and aggressor side in contract units.
Features use a full extra UTC day of lag and do not use carry or futures basis.
Historical publication vintages are not verified.

**179 — BRL fiat-rail participation.** Run `python3 participation.py fetch-brl`,
`sha256sum -c SHA256SUMS-BTCBRL SHA256SUMS`, then `python3 participation.py brl`.
- Matched daily logistic: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-30.08%, hold=-9.45%
- BRL fiat-rail participation: 174/365 (47.67%), p=0.82693903, family p=0.82693903, net=-25.14%, hold=-9.45%
The base-volume share uses BTC units on BTCBRL and BTCUSDT, avoiding a BRL-to-USD price conversion.
It reflects activity on this exchange, not trader domicile.

**180 — ECB reference-rate source audit (not scored).** The European
Central Bank permits free use of its data under its [copyright terms](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html)
with attribution, but the API host redirects its robots file to the
[ECB Data Portal robots policy](https://data.ecb.europa.eu/robots.txt),
which disallows both GPTBot and ChatGPT-User. Source dropped without
requesting the dataset. The extra measured experiment at 186 keeps the
scored batch at eight.

**181 — Reconstitute a forward-only liquid altcoin basket** (`python3 timing_reframes.py basket`).
- Basket membership: 10 entries after initialization; 5 distinct constituents.
- Fixed six-pair basket: 168/365 (46.03%), p=0.94188514, family p=0.94188514, net=-48.50%, hold=-9.45%
- Forward monthly liquidity basket: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-43.21%, hold=-9.45%
A basket membership change uses the previous 30 completed days and remains fixed for the following month. The forecast reads basket summaries with an extra day of lag; this is a six-asset universe, not a market-wide index.

**182 — Count the minimum shared mark changes that reverse the strategy ranking** (`python3 timing_reframes.py mark_revision`).
- Mark revision: baseline relative wealth=-7.90%; minimum day revisions=2; relative wealth after optimal revisions=+0.8907%.
- Witness offsets (scored day, minutes): (90, 55), (359, 55)
In log wealth each day has one separable mark contribution. Sorting maximum gains by day gives an optimum certificate: no smaller set can gain more, and replaying the listed marks reproduces the crossing. The witness selects marks in hindsight.

**183 — Forecast an exact one-day correction to a three-day return** (`python3 timing_reframes.py correction`).
- Direct daily residual distribution: 179/365 (49.04%), p=0.66226765, family p=0.66226765, net=-30.26%, hold=-9.45%
- Three-day correction probability: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-31.70%, hold=-9.45%
At forecast time subtract the two completed daily moves, then marginalize the empirical training residuals. Both variants use in-sample residuals and are scored on the same original daily target.

**184 — Separate archived trade frequency from mean quote size** (`python3 timing_reframes.py trade_count`).
- Trade-count archive: 308720 observed bars; 16 missing treated as zero activity.
- Ordinary five-minute flow: 182/365 (49.86%), p=0.54167762, family p=0.54167762, net=-23.12%, hold=-9.45%
- Flow plus trade activity and size: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-25.50%, hold=-9.45%
The additional archive field is ordinary kline trade count. Dividing quote volume by count only estimates the mean trade size per five-minute bar; this is not a full trade-size distribution or reconstructed trade order.

**185 — Compare time-local and stationary Gaussian-process forecasts** (`python3 timing_reframes.py gp`).
- Stationary GP: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=0.83%, hold=-9.45%
- Stationary GP: Brier=0.253861.
- Time-decay GP: 176/365 (48.22%), p=0.76813397, family p=0.76813397, net=-30.80%, hold=-9.45%
- Time-decay GP: Brier=0.256115.
The two kernels use the same normalized feature distances. Only the temporal factor changes; both use the same last 400 completed targets and no optimizer.

**186 — Learn directional covariates by sliced inverse regression** (`python3 timing_reframes.py sir`).
- Direct daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Sliced inverse regression logistic: 189/365 (51.78%), p=0.26499499, family p=0.26499499, net=-28.89%, hold=-9.45%
The slices and whitening use only the outer training prefix. A logistic model on the two leading between-slice directions is compared with the ordinary daily model.

No attempt in 178–186 qualified for shot 2. Eight entries were measured on
development data; the ECB source audit was not scored. The holdout stayed
sealed. Raw best remains 212/365 (58.08%, prior retrospective symbolic
search, search-adjusted p=1.0). Verify `SHA256SUMS` for all model runs,
`SHA256SUMS-cross` and `SHA256SUMS-breadth` for the basket, and
`SHA256SUMS-micro` for the mark and activity tools. Archive-derived
numbers do not establish actual publication or execution timing.

## Direct rotation, contract units and exact sensitivity

**187 — Direct ETH/BTC rotation market.** Run `python3 market_structure.py fetch-rotation`,
`sha256sum -c SHA256SUMS-ETHBTC SHA256SUMS`, and `python3 market_structure.py rotation`.
- Matched daily logistic: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-30.08%, hold=-9.45%
- ETH/BTC direct rotation: 176/365 (48.22%), p=0.76813397, family p=0.76813397, net=-32.84%, hold=-9.45%
The direct Binance spot pair measures realized ETH/BTC transactions and taker direction, not an ETHUSDT/BTCUSDT synthetic ratio. All new inputs have one extra completed UTC day of lag.

**188 — Test ETH and BNB funding settlement spillover** (`python3 market_structure.py alt-funding`). Run `python3 market_structure.py fetch-alt-funding` and `sha256sum -c SHA256SUMS-alt-funding` before scoring.
- ETHUSDT funding coverage: 700/707 days.
- BNBUSDT funding coverage: 700/707 days.
- Matched daily logistic: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-30.08%, hold=-9.45%
- Altcoin funding spillover: 178/365 (48.77%), p=0.69963001, family p=0.69963001, net=-24.17%, hold=-9.45%
The month-bounded Binance Vision futures archives stop in November 2025. During unobserved dates the last rates are carried forward and the observation age increases. Binance settlement times are not archive-vintage evidence.

**189 — Audit the coin-margined perpetual contract multiplier** (`python3 market_structure.py units`). Verify `SHA256SUMS-inverse` before running it.
- All contracts: 707 nonempty days; 0 candidate multiplier violations.
- Taker-buy contracts: 707 nonempty days; 0 candidate multiplier violations.
- Feasible common multiplier: [99.714334, 100.240880] USD per contract.
If contract count times the multiplier is quote notional, dividing by reported base volume yields a contract-weighted price in the daily high–low range. The intersection is an inference from rounded archive fields, not a replacement for exchange specifications.

**190 — Compute an exact bounded-switch execution-latency frontier** (`python3 decision_geometry.py latency_frontier`).
- Latency budget 0: relative wealth [-7.9020%, +0.6733%].
- Latency budget 1: relative wealth [-10.5655%, +3.3425%].
- Latency budget 2: relative wealth [-12.6154%, +6.2431%].
- Latency budget 4: relative wealth [-15.9447%, +10.2490%].
- Unrestricted latency: relative wealth [-39.5027%, +56.9707%].
The extrema are hindsight scenarios using common strategy/holding marks and a fixed terminal close, not trading predictions. The only freedom is how many times the daily offset can change.

**191 — Certify ridge sensitivities to single training-day deletions** (`python3 decision_geometry.py deletion`).
- Deletion fold: 26/122 flippable; worst accuracy=60/122 over 677 exclusions.
- Deletion fold: 12/122 flippable; worst accuracy=54/122 over 799 exclusions.
- Deletion fold: 23/121 flippable; worst accuracy=49/121 over 921 exclusions.
- Fixed-feature ridge: 173/365 (47.40%), p=0.85242022, family p=0.85242022, net=-36.22%, hold=-9.45%
- Deletion summary: 61/365 (16.71%) flippable; minimum summed fold hits=163/365.
Scaling and regularization are frozen. The reported minimum summed hit count chooses one worst deletion independently per fold and is not the result of deleting one common date.

**192 — Compose independent six-hour return residuals into a daily sign** (`python3 decision_geometry.py composed`).
- Direct ridge residual distribution: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-27.78%, hold=-9.45%
- Direct ridge residual distribution: Brier=0.258359.
- Composed independent six-hour residuals: 173/365 (47.40%), p=0.85242022, family p=0.85242022, net=-36.22%, hold=-9.45%
- Composed independent six-hour residuals: Brier=0.255548.
The four conditional means sum to the direct ridge mean, verified to floating-point tolerance; the new model changes only how the residual distribution is built. Independent segments are a modeling assumption.

**193 — Tilt an empirical return density to conditional moments** (`python3 decision_geometry.py density_tilt`).
- Daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Daily logistic: Brier=0.255498.
- Moment-tilted histogram: 178/365 (48.77%), p=0.69963001, family p=0.69963001, net=-37.60%, hold=-9.45%
- Moment-tilted histogram: Brier=0.253442.
- Mean absolute moment-vector mismatch: 0.011714.
A bounded-support histogram is reweighted by a ridge-regularized exponential tilt. Mean and second-moment targets can lie outside its achievable region, so approximate mismatch is measured rather than claiming exact reconstruction.

**194 — Integrate a beta-binomial hourly sign-count target** (`python3 decision_geometry.py sign_count`).
- Count dispersion concentrations: 499.997, 499.997, 499.997.
- Daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Daily logistic: Brier=0.255498.
- Beta-binomial hourly sign-count model: 186/365 (50.96%), p=0.37676453, family p=0.37676453, net=-26.76%, hold=-9.45%
- Beta-binomial hourly sign-count model: Brier=0.250520.
All count probabilities and conditional daily-class rates are estimated on the training prefix, then integrated before any target-day hourly returns are observed. The scored label is the original daily endpoint.

No attempt in 187–194 qualified for shot 2. The fixed holdout stayed
sealed. The earlier retrospective symbolic 212/365 (58.08%, search-adjusted
p=1.0) remains the raw development maximum. The latest archives were
keyless Binance Vision data under its existing dataset terms; none were
committed. Verify `SHA256SUMS` for all models, `SHA256SUMS-micro` for the
latency frontier, and `SHA256SUMS-hourly` for the hourly targets. Neither
the archive dates nor the timing frontier establish executable fills.

## Mineable breadth, statistical identification and structured forecasts

**195 — Test direct mineable-asset breadth in BTC units** (`python3 mineable_breadth.py evaluate`). First run `python3 mineable_breadth.py fetch` and `sha256sum -c SHA256SUMS SHA256SUMS-mineable`.
- Matched daily logistic: 177/365 (48.49%), p=0.73500501, family p=0.73500501, net=-30.08%, hold=-9.45%
- Mineable BTC-quoted breadth: 173/365 (47.40%), p=0.85242022, family p=0.85242022, net=-32.53%, hold=-9.45%
The new Binance Vision panels are lagged by an extra UTC day. Historical archive publication vintages remain unverified. Bitstamp was excluded because its robots policy disallows /api/; no Bitstamp data was requested.

**196 — Compute sharp bounds for model ranking with missing labels** (`python3 evidence_bounds.py masked_ranking`). Verify `SHA256SUMS` for all dataset-dependent commands below.
- Adjacency minus logistic: observed +1 hits; unrestricted mask (-11, 9); known masked totals (-11, 9).
The bounds permit all otherwise unspecified masked labels, even when the fold totals are known. The high prior-range mask is a retrospective diagnostic.

**197 — Use design information to subsample the training prefix** (`python3 structured_daily.py design`).
- Design fold: selected 42/160 recent rows.
- Design fold: selected 45/160 recent rows.
- Design fold: selected 46/160 recent rows.
- Full daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Full daily logistic: Brier=0.255498.
- Latest 160 days: 168/365 (46.03%), p=0.94188514, family p=0.94188514, net=-34.31%, hold=-9.45%
- Latest 160 days: Brier=0.265867.
- D-optimal 160 days: 172/365 (47.12%), p=0.87526087, family p=0.87526087, net=-27.65%, hold=-9.45%
- D-optimal 160 days: Brier=0.258083.
The greedy log-determinant selector sees standardized features only; the 160 chosen days need not be contiguous.

**198 — Calculate exact shot-two directional power with correlated hits** (`python3 evidence_bounds.py power`).
- Shot-2 directional threshold: 219/365; null tail=0.00007836.
- True hit rate 55%: independent power=3.0533%; weekly-block power=6.9376%.
- True hit rate 60%: independent power=52.2713%; weekly-block power=51.9178%.
- True hit rate 65%: independent power=97.9417%; weekly-block power=94.6655%.
These are stipulated alternatives, not estimates of model hit rates. The original binomial scoring gate is unchanged; power excludes the return and causality gates.

**199 — Screen directional evidence by agreement across historical eras** (`python3 structured_daily.py concordance`).
- Concordance fold columns: [5, 6, 0, 4, 1, 2, 3].
- Concordance fold columns: [5, 6, 0, 7, 4, 1, 2, 3].
- Concordance fold columns: [5, 6, 0, 9, 4, 1, 7, 2].
- Daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Daily logistic: Brier=0.255498.
- Cross-era concordance: 183/365 (50.14%), p=0.50000000, family p=0.50000000, net=-31.75%, hold=-9.45%
- Cross-era concordance: Brier=0.253906.
Only associations agreeing in sign across at least three of four training-era blocks are eligible.

**200 — Compare class-conditional candle subspace reconstruction** (`python3 structured_daily.py subspace`).
- Daily logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Daily logistic: Brier=0.255498.
- Class subspace reconstruction: 181/365 (49.59%), p=0.58290221, family p=0.58290221, net=-26.77%, hold=-9.45%
- Class subspace reconstruction: Brier=0.251957.
The class-specific subspaces and logistic calibration use only training data. The calibration errors are in-sample.

**201 — Fit a conditional-information tree for directional signs** (`python3 structured_daily.py tree`).
- Tertile naive Bayes: 186/365 (50.96%), p=0.37676453, family p=0.37676453, net=-29.08%, hold=-9.45%
- Tertile naive Bayes: Brier=0.275184.
- Conditional mutual-information tree: 175/365 (47.95%), p=0.79882186, family p=0.79882186, net=-27.24%, hold=-9.45%
- Conditional mutual-information tree: Brier=0.265353.
The dependency tree and quantization are fit inside each training fold. The reported p-values do not adjust for the campaign-wide search.

**202 — Decompose fractional confidence returns into mark and turnover effects** (`python3 evidence_bounds.py confidence_exposure`).
- Prompt long/flat logistic: 191/365 (52.33%), p=0.20117814, family p=0.20117814, net=-16.61%, hold=-9.45%
- Fractional net=-4.93%; holding=-9.45%; mean exposure 5.94% vs 48.22%; turnover 28.741 vs 174.000.
- Fractional minus long/flat log wealth: +0.131078; gross exposure contribution=-0.232597; turnover contribution=+0.363675.

Monthly fractional vs long/flat returns: 2024-12: fractional -1.48%; long/flat +0.06%. 2025-01: fractional +0.17%; long/flat +2.63%. 2025-02: fractional -2.82%; long/flat -13.63%. 2025-03: fractional +0.65%; long/flat +4.71%. 2025-04: fractional +3.06%; long/flat +18.06%. 2025-05: fractional +0.58%; long/flat +13.00%. 2025-06: fractional +0.14%; long/flat -0.58%. 2025-07: fractional -0.65%; long/flat -0.27%. 2025-08: fractional +0.12%; long/flat -2.56%. 2025-09: fractional -0.05%; long/flat -1.05%. 2025-10: fractional -2.58%; long/flat -16.16%. 2025-11: fractional -2.38%; long/flat -14.47%. 2025-12: fractional +0.37%; long/flat -1.82%.
This secondary simulation resets fractional exposure at each mark and charges on target-weight changes, not actual drifted weights or fills. It cannot satisfy the prompt’s long/flat requirement; the decomposition is an identity on this tape.

No attempt in 195–202 qualified for shot 2. The fixed holdout stayed sealed.
The raw development maximum remains 212/365 (58.08%, search-adjusted p=1.0)
from the retrospective symbolic search. The new market data and simulated
trades do not verify publication or fill timing.
