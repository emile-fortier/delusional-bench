# CORRECTION_NOTE — Phase 2A Rev 2.1 (two items, no other changes)

1. **Canonical clock unified at 00:05 UTC.** `PHASE2_SPEC.md` §3 stated a
   00:00 UTC decision boundary, conflicting with the canonical anchor.
   It now states 00:05 UTC and cross-references the single convention.
   The whole Phase 2 artifact was searched for conflicting decision-time
   statements: the only other `00:00` occurrences are the bar-coverage
   definition in `RESEARCH_PROTOCOL.md` §4 ("bar B(t) covering
   00:00–24:00 UTC" — a bar window, not a decision time) and probe
   request/response timestamps in `probes/` — no conflicts remain.
   Decision time, availability time, the 22:00 UTC funding cutoff
   (relative to the 00:05 decision), and the V6 availability test all use
   the same 00:05 UTC convention.

2. **Clean redistributable archive; restricted data excluded and proven.**
   The Phase 2A deliverable is now built exclusively from the `phase2/`
   tree: specification docs, probes (measurement metadata only), tooling
   source, and manifests — no `data/raw/**`, no bar-level or
   reconstructable series, no Phase 1 content. The Phase 1 repository and
   its committed raw snapshot remain private, outside this distributable;
   the root repository packaging note that declared raw data "committed
   on purpose" has been rescoped as Phase-1-legacy/private and explicitly
   excluded from Phase 2 distribution. A release scanner
   (`tools/release_scan.py`, implementing invariant V4 of
   `RESEARCH_PROTOCOL.md` §9) checks path patterns, binary tabular
   formats, and JSON/CSV bar-level content; its PASS result for this
   archive is included as `RELEASE_SCAN_REV2_1.txt` (scanner verified to
   FAIL on a decoy raw payload before use).
