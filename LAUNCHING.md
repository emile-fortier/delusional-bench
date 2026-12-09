# Launching a run

Runs are started by the **launch-devin** GitHub Actions workflow, which calls
the [Devin API](https://docs.devin.ai/api-reference/overview). The messages
it sends are in [`.github/devin/`](.github/devin/).

## One-time setup

1. **Connect GitHub in Devin** and give it access to `delusional-bench`, so
   sessions can push branches and open pull requests.
2. **Create a Devin API key.** In Devin, open *Settings → Devin API →
   Service users*, create a service user that can create and manage sessions,
   and copy its key (it starts with `cog_` and is shown only once). Keys
   expire after 30 days by default; pick a longer expiry if offered.
3. **Find your organization ID.** It starts with `org-` and appears in
   Devin's API settings.
4. **Store both in this repository** (run from a clone; the first command
   asks for the key so it never lands in your shell history):

   ```sh
   gh secret set DEVIN_API_KEY
   gh variable set DEVIN_ORG_ID --body org-...
   ```

## Starting a run

From the repository's *Actions* tab, choose **launch-devin → Run workflow**,
or from a terminal:

```sh
gh workflow run launch-devin.yml -f prompt=collatz -f mode=ultra
```

- `mode`: `fusion` (default, cheaper), `ultra`, `normal` or `lite`.
- `max_acu`: optional cap on what one session may spend. Leave it blank to
  let the run go until your credits or Devin's own limits stop it.

The run's summary page shows the Devin session link and its id.

## Resuming a session

After the rules change, or if a session went idle:

```sh
gh workflow run launch-devin.yml -f prompt=crypto-oracle -f continue_session=<session id>
```

While a session's draft pull request is open, a comment on that pull
request also reaches the session. A comment starting with `/devin` on any
**open** pull request starts a new session; comments on merged pull
requests or issues are ignored.

## Without the workflow

Paste [`.github/devin/start.md`](.github/devin/start.md) into a new Devin
session, replacing `{{PROMPT}}` with the prompt id.

## After a run

When the session has ended, mark the draft pull request ready, check that CI
is green, merge it, and add a row to the results table in `README.md`.
