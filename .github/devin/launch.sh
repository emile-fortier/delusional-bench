#!/usr/bin/env bash
# Starts a new Devin session on a prompt, or resumes an existing one.
# Uses the Devin v3 API: https://docs.devin.ai/api-reference/overview
set -euo pipefail
die() { echo "::error::$*"; exit 1; }

[ -n "${DEVIN_API_KEY:-}" ] || die "Repository secret DEVIN_API_KEY is not set (see LAUNCHING.md)."
[[ "${DEVIN_ORG_ID:-}" =~ ^org-[A-Za-z0-9_-]+$ ]] \
  || die "Repository variable DEVIN_ORG_ID must be set to your organization ID (starts with org-)."
[[ "$PROMPT_ID" =~ ^[a-z0-9-]+$ && -f "prompts/$PROMPT_ID.md" ]] \
  || die "Unknown prompt '$PROMPT_ID': no prompts/$PROMPT_ID.md."

api="https://api.devin.ai/v3/organizations/$DEVIN_ORG_ID/sessions"
render() { sed "s/{{PROMPT}}/$PROMPT_ID/g" ".github/devin/$1.md"; }

if [ -n "${SESSION:-}" ]; then
  [[ "$SESSION" =~ ^[A-Za-z0-9_-]+$ ]] || die "Session id '$SESSION' has unexpected characters."
  [[ "$SESSION" == devin-* ]] || SESSION="devin-$SESSION"
  url="$api/$SESSION/messages"
  body=$(jq -n --arg m "$(render continue)" '{message: $m}')
  action="Resumed session $SESSION"
else
  if [ -n "${MAX_ACU:-}" ]; then
    [[ "$MAX_ACU" =~ ^[1-9][0-9]*$ ]] || die "max_acu must be a positive whole number."
  fi
  url="$api"
  body=$(jq -n --arg p "$(render start)" --arg id "$PROMPT_ID" --arg mode "$MODE" --arg acu "${MAX_ACU:-}" '
    {prompt: $p, title: ("delusional-bench: " + $id), devin_mode: $mode,
     tags: ["delusional-bench", $id]}
    + (if $acu == "" then {} else {max_acu_limit: ($acu | tonumber)} end)')
  action="Started a new session on $PROMPT_ID ($MODE)"
fi

response=$(curl -sS --fail-with-body --max-time 60 -X POST "$url" \
  -H "Authorization: Bearer $DEVIN_API_KEY" \
  -H "Content-Type: application/json" \
  --data "$body") || die "Devin API request failed: $response"

session_url=$(jq -r '.url // empty' <<<"$response")
session_id=$(jq -r '.session_id // empty' <<<"$response")
status=$(jq -r '.status // empty' <<<"$response")
echo "$action: ${session_url:-$session_id} ${status:+(status: $status)}"
{
  echo "### $action"
  [ -n "$session_url" ] && echo "Session: $session_url"
  [ -n "$session_id" ] && echo "Session id: \`$session_id\` (use it to resume later)"
} >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
