#!/usr/bin/env bash
# Clean-environment verification: recreate the project in a temp dir (git
# clone of HEAD when run from a git checkout; a filtered copy when run from
# a distributed ZIP extraction with no .git), rebuild everything offline
# from the frozen snapshot, run the test suite, replay Phases 3-5, and
# compare every result JSON byte-for-byte against the shipped versions.
set -euo pipefail

SRC=$(cd "$(dirname "$0")/.." && pwd)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

if command -v git > /dev/null && git -C "$SRC" rev-parse --git-dir > /dev/null 2>&1; then
  echo "== cloning HEAD into $TMP/clean =="
  git clone -q --no-hardlinks "$SRC" "$TMP/clean"
else
  echo "== no git repository: copying project into $TMP/clean =="
  mkdir -p "$TMP/clean"
  (cd "$SRC" && tar cf - --exclude=./.git --exclude=./.venv \
      --exclude='__pycache__' --exclude='*.pyc' .) | tar xf - -C "$TMP/clean"
fi
cd "$TMP/clean"

echo "== uv sync (pinned lockfile) =="
uv sync -q

echo "== offline ingest from frozen cache =="
DFQ_OFFLINE=1 uv run python scripts/ingest.py > /dev/null

echo "== snapshot integrity =="
uv run python scripts/freeze_data.py --verify

echo "== test suite =="
uv run pytest -q

echo "== replaying phases 3-5 offline =="
DFQ_OFFLINE=1 uv run python scripts/run_phase3.py > /dev/null
DFQ_OFFLINE=1 uv run python scripts/run_ml.py > /dev/null
DFQ_OFFLINE=1 uv run python scripts/run_holdout.py --reproduce > /dev/null

echo "== comparing results byte-for-byte =="
fail=0
for f in data_quality.json data_manifest.json trial_registry.json \
         phase3_backtests.json phase4_ml.json ml_selected_config.json \
         holdout_preregistration.json holdout_results.json; do
  if cmp -s "results/$f" "$SRC/results/$f"; then
    echo "  OK   $f"
  else
    echo "  DIFF $f"
    fail=1
  fi
done
[ "$fail" -eq 0 ] && echo "clean-environment verification PASSED" || {
  echo "clean-environment verification FAILED"; exit 1; }
