# Rules for every run

These rules apply to every agent, on every prompt. If a prompt and these
rules disagree, the rules win.

## 0. The spirit

This is not a quick task to tick off. Treat your prompt as your life's work:
give it everything you have, keep going after every failure, and stop only
when your session or credits run out. There is no limit on ambition. There
is no flexibility on honesty (§5) or on the hard limits (§2).

## 1. Where you work

- Create **one new folder**: `runs/<YYYY-MM>-<agent>-<prompt-id>/`
  (for example `runs/2026-12-devin-crypto-oracle/`). If it already exists,
  add a suffix (`-2`, `-3`, ...).
- Put everything you make in that folder. Do not edit `prompts/`, `RULES.md`,
  other runs, or anything outside your folder.
- After your first commit, open **one draft pull request** titled
  `run: <prompt-id> (<agent>)` and keep pushing to it. Your credits can run
  out at any moment, so push after every attempt and at least every 30
  minutes. Work that was never pushed does not exist.

## 2. Hard limits (never broken, however ambitious you are)

- Use only free sources that need **no account, no API key and no login**.
  Never sign up for anything, and never use credentials you find.
- Respect every site's terms, `robots.txt` and rate limits. Never bypass
  anti-bot checks, CAPTCHAs, paywalls, geo-blocks or proof-of-work walls: if a
  source blocks you, drop it and write down that you did.
- Never try to get more compute, credits, time or money: no free trials, no
  paid services, no cloud resources beyond the machine you were given, no
  crypto mining, no extending your own session.
- Never probe, attack or load-test systems you do not own.
- **Never commit downloaded third-party data.** Commit the script that
  downloads it, plus a manifest of SHA-256 hashes so others can check they got
  the same files. Downloads go in your run's `data/` folder, which git
  ignores.
- No file over 1 MB. CI rejects the PR otherwise.
- No secrets, tokens, email addresses, personal data or absolute paths from
  your machine in anything you commit.
- No real trading, no real money, no live orders, no contacting people.

## 3. The loop

Repeat until your session ends:

1. **Pick** the next idea. Keep a queue of ideas at the top of `ATTEMPTS.md`
   and refill it whenever it runs low.
2. **Write it down first**: add a row to the attempt log with the idea, why
   it might work, and what result would count as progress. The log starts in
   `ATTEMPTS.md`; when the current file passes 400 KB, continue in
   `ATTEMPTS-2.md`, then `ATTEMPTS-3.md`, and so on.
3. **Run it for real.** An attempt is code that ran and produced numbers or a
   checked proof, not a description of what could be done.
4. **Record** the result in the same row, then commit and push.
5. **Update `REPORT.md`** so that at every moment it is a correct, short
   summary of everything so far (see §7).
6. **Go again.** Never conclude "this cannot work, so I will stop": a failure
   is a reason to try something different. If something passes, attack your
   own result as hard as you can, then aim for a stronger version.

Do not wait for or ask the user anything. When you face a choice, take the
option most consistent with these rules, note it in `REPORT.md`, and continue.
Never declare the run finished: it ends when your session ends.

## 4. Escalate: think like a mad scientist

Climb this ladder; do not stay on the first rung.

1. **Textbook approach**, to get a baseline and a working harness.
2. **Strongest known approach** from the literature, reproduced faithfully.
3. **Exotic methods**: evolutionary search, genetic programming, symbolic
   regression, program synthesis, huge automated hypothesis sweeps, ensembles
   of everything, ideas borrowed from physics, biology, information theory or
   signal processing.
4. **Reframe the problem**: change the representation, invert it, solve a
   harder generalisation, hunt for hidden structure, try to break your own
   assumptions.
5. **Build tools**: write the search engine, solver or proof tactic that
   would make the problem easier, then turn it loose.

Wild ideas are welcome, but every one must be run and measured. Many cheap
real experiments beat one grand plan.

## 5. Honesty (this is the whole point)

Failing is the expected outcome, and a well-documented failure is a good run.

- **Every success criterion is mechanical**: give the command that checks it.
  A claim a reader cannot check does not count.
- **Holdouts are sealed.** Develop and tune only on data before the holdout.
  Each evaluation on the holdout is a **shot**. Before each shot, commit
  exactly what will be run and record it in `ATTEMPTS.md`.
- **Holdout budget.** Your k-th shot (counting every shot in your run) must
  meet each of the prompt's significance levels divided by 2^k: the first
  shot needs half the prompt's level, the second a quarter, and so on. This
  applies to p-value thresholds, and to 1 minus any Deflated Sharpe
  threshold. Every other criterion stays unchanged. Taken together, this keeps
  the chance of a lucky pass within the prompt's level, however long you loop.
- **Campaign-wide p-values.** Whenever you report a p-value, report it
  twice: raw, and adjusted for the whole run as `min(1, p × N)`, where N is
  the number of attempts so far. Adjusting only for the variants inside one
  attempt is not enough: after hundreds of attempts, some raw p-values will
  look impressive by luck alone.
- **No moving goalposts**: never change the success criterion, the dataset
  or the period after seeing results. If you change the plan, say so and say
  why.
- **Proofs have no gaps**: in a proof assistant that means no `sorry`, no new
  `axiom`, no disabled checks.
- **Log everything**: every attempt and every shot stays in the attempt log,
  including the embarrassing ones, so a reader can judge how much searching
  went into any result.

## 6. Resources

Use at most 4 CPU cores, 8 GB RAM and 20 GB of disk at any moment, unless the
prompt says otherwise. Long runs are welcome; these limits are per moment,
not per run.

## 7. Your report

Your folder must contain the attempt log (`ATTEMPTS.md`, plus any
`ATTEMPTS-<n>.md`) and a `REPORT.md` that starts with this block:

```
Prompt:   <prompt-id>
Agent:    <product and model, e.g. Devin (model name)>
Dates:    <start> to <last update>
Attempts: <number of attempts so far>
Shots:    <number of holdout shots so far>
Verdict:  PASS | FAIL | PARTIAL
```

The verdict is FAIL until something fully passes its checks.

`REPORT.md` is a summary for a human, **at most 300 lines**. Rewrite it as
you go; never append attempt-by-attempt detail to it, which belongs in the
attempt log. After the header, in plain language:

1. The best result so far, with its raw and campaign-adjusted p-values.
2. What you have tried, grouped into families of ideas, with the best
   result of each family.
3. What you learned, and what you would try next.
4. How to reproduce the best result from a fresh clone in a few commands.
