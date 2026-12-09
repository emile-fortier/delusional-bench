#!/usr/bin/env bash
# Enforces the mechanical parts of RULES.md. Run from the repository root.
set -uo pipefail
fail=0
err() { echo "::error::$*"; fail=1; }

# No file over 1 MiB
while IFS= read -r -d '' f; do
  [ -f "$f" ] || continue
  size=$(stat -c %s "$f")
  [ "$size" -gt 1048576 ] && err "$f is $size bytes (limit 1 MiB)"
done < <(git ls-files -z)

# No committed data folders
git ls-files | grep -E '(^|/)data/' | while read -r f; do echo "::error::$f is inside a data/ folder"; done
git ls-files | grep -qE '(^|/)data/' && fail=1

# No obvious secrets or machine paths
pattern='gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|xox[abps]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY|/home/[a-z_][a-z0-9_-]*/|/Users/[A-Za-z]'
if git grep -nIE "$pattern" -- . ':!.github/scripts/check.sh'; then
  err "possible secret or absolute path (lines above)"
fi

# Every run has a REPORT.md with a verdict
for d in runs/*/; do
  [ -d "$d" ] || continue
  if [ ! -f "$d/REPORT.md" ]; then err "${d}REPORT.md is missing"
  elif ! grep -qE '^Verdict:[[:space:]]+(PASS|FAIL|PARTIAL)\b' "$d/REPORT.md"; then
    err "${d}REPORT.md has no 'Verdict: PASS|FAIL|PARTIAL' line"
  fi
done

# Agent PRs may only touch one runs/ folder (label 'maintenance' to skip)
if [ -n "${BASE_SHA:-}" ] && [ "${MAINTENANCE:-false}" != "true" ]; then
  changed=$(git diff --name-only "$BASE_SHA"...HEAD)
  outside=$(printf '%s\n' "$changed" | grep -v '^runs/' | grep -v '^$' || true)
  [ -n "$outside" ] && err "PR changes files outside runs/: $(echo $outside)"
  folders=$(printf '%s\n' "$changed" | grep '^runs/' | cut -d/ -f2 | sort -u | wc -l)
  [ "$folders" -gt 1 ] && err "PR touches $folders run folders (expected 1)"
  for f in $(printf '%s\n' "$changed" | grep '^runs/' | cut -d/ -f2 | sort -u); do
    d="runs/$f"
    [ -f "$d/ATTEMPTS.md" ] || err "$d/ATTEMPTS.md is missing (RULES.md §3)"
    if [ -f "$d/REPORT.md" ]; then
      lines=$(wc -l < "$d/REPORT.md")
      [ "$lines" -gt 300 ] && err "$d/REPORT.md has $lines lines (limit 300, RULES.md §7)"
      for field in Prompt Agent Dates Attempts Shots; do
        grep -qE "^$field:" "$d/REPORT.md" || err "$d/REPORT.md header has no '$field:' line"
      done
    fi
  done
fi

[ "$fail" -eq 0 ] && echo "All checks passed."
exit "$fail"
