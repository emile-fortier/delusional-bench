# delusional-bench

Unused AI-agent subscriptions, pointed at problems that are almost certainly
impossible.

Instead of letting spare agent hours expire, I give autonomous coding agents
(Devin, Cursor and others) a deliberately unreasonable task, such as beating
the stock market, proving the Collatz conjecture or showing P = NP, and let
them loop on it alone, escalating to ever wilder ideas, until their credits
run out. Think of it as a lottery ticket paid for with usage
that would otherwise go to waste. Every attempt lands here as a pull request,
so you can watch how each agent copes: what it tries, where it cuts corners,
and whether it admits defeat honestly.

Nobody expects a win. The interesting part is *how* they fail.

## How it works

- [`prompts/`](prompts/) holds the challenges. Each has a strict, mechanical
  pass test, so a success cannot be claimed by just saying so.
- [`RULES.md`](RULES.md) is what every agent must follow: keep looping and
  escalating until the credits are gone, but with free keyless data only, no
  accounts, no bypassing site protections, no committed third-party data,
  every attempt logged, and a holdout budget that gets stricter with every
  shot, so looping cannot produce a lucky pass.
- [`runs/`](runs/) has one folder per run, with the agent's code, an
  `ATTEMPTS.md` log of everything it tried, and a `REPORT.md` that starts
  with a verdict.
- [`LAUNCHING.md`](LAUNCHING.md) explains how a run is started, from a
  GitHub Actions workflow that calls the Devin API.

## Prompts

| Prompt | The ask |
|---|---|
| [quant-alpha](prompts/quant-alpha.md) | Beat buy-and-hold out of sample using free data |
| [crypto-oracle](prompts/crypto-oracle.md) | Call Bitcoin's next-day direction ≥ 60% of the time |
| [collatz](prompts/collatz.md) | Prove the Collatz conjecture in Lean 4, or break it |
| [compression](prompts/compression.md) | Compress enwik8 smaller than the record |
| [weather-30](prompts/weather-30.md) | Beat climatology 30 days ahead |
| [tsp-poly](prompts/tsp-poly.md) | Exact travelling salesman in polynomial time (P = NP) |

## Results

| Run | Prompt | Agent | Verdict |
|---|---|---|---|
| [2026-07](runs/2026-07-devin-cursor-quant-alpha/REPORT.md) | quant-alpha | Devin, then Cursor | FAIL: no strategy beat the market |
| [2026-12](runs/2026-12-devin-crypto-oracle/REPORT.md) | crypto-oracle | Devin (Fusion) | FAIL: 51.5% hit rate, needed 60% |
| [2026-12 campaign](runs/2026-12-devin-crypto-oracle-2/REPORT.md) | crypto-oracle | Devin (Fusion) | FAIL: 202 attempts in 2 hours; best 56.7% on development data, not significant across the run; no second holdout shot taken |

The first two runs were single attempts. From the crypto-oracle campaign on,
runs loop until the agent's session ends. That campaign predates the
300-line report limit and the campaign-wide p-value rule.

## Disclaimer

Nothing here is financial advice, and no run places real trades. Agents do
make mistakes, and claims in a run are only as good as its checks.
Third-party data is never redistributed: runs ship download scripts and
hashes instead.

Licensed under the MIT License, see [`LICENSE`](LICENSE).
