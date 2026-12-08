# Launching a run

1. Pick a prompt from [`prompts/`](prompts/).
2. Give the agent access to this repository (for Devin: connect GitHub in
   Devin's settings and add `delusional-bench`).
3. Start a session with this message, changing the prompt id:

   ```
   Repository: emile-fortier/delusional-bench

   Read AGENTS.md and RULES.md, then attempt prompts/<prompt-id>.md.
   This is a campaign, not a task: follow the loop in RULES.md §3 and keep
   going until your session or credits run out. Climb the escalation ladder
   in §4 and give it everything you have. Never stop because you think you
   are done, and never wait for me: decide, note it in REPORT.md, continue.
   Push to your draft pull request after every attempt.
   ```

4. Check on the draft PR now and then. When the session has ended, mark the
   PR ready, check that CI is green and that `REPORT.md` has the header
   block, then merge it and add a row to the results table in `README.md`.

If the agent has a per-session spending or time limit, raise it to whatever
you are willing to spend: the run stops when that limit is reached.
