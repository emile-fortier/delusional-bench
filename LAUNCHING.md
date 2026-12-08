# Launching a run

1. Pick a prompt from [`prompts/`](prompts/).
2. Give the agent access to this repository (for Devin: connect GitHub in
   Devin's settings and add `delusional-bench`).
3. Start a session with this message, changing the prompt id:

   ```
   Repository: emile-fortier/delusional-bench
   Read AGENTS.md and RULES.md, then attempt prompts/<prompt-id>.md.
   Follow RULES.md exactly. Work only in a new runs/ folder, and finish by
   opening one pull request with your REPORT.md.
   ```

4. When the PR arrives, check that CI is green and that `REPORT.md` has the
   header block, then merge it and add a row to the results table in
   `README.md`.
