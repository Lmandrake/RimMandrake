# Whole waste read: acceptance/lint_reads_promise_breaks_accept.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 334 (owner card 2026-12-16).
Read all 107 lines (5,367 bytes) at origin/main `5d12aad986a3bd97c52e3a337b302b3f7d88904c` on 2026-12-16.
Source SHA256: `e28c3c40b66057e05f5fe917c7b32ece75160d8b2d1005e9d47a23f4c9236060`.
The flag at `infrastructure/state/code_review/flags/BENCH.jsonl:407` (2026-12-05) stays; this read does not clear it.

## Recurring caller

The light pass named a door pipeline check. Confirmed: `./publish` (publish.py `pipeline_checks`) runs it through
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.acceptance.lint_reads_promise_breaks_accept.py.json`. Its
inputs are only the three boundary pages, `design/specs/2026-11-19-{seat-restart,designer-stage,maturation}-reads/boundary.md`,
plus its own `pipeline_files` glob (no `any_change`). So the check runs at a landing only when one of those four files
changes: 5 commits touched them since 2026-11-16 [measured, git log]. Its own selftest,
`selftest_lint_reads_promise_breaks.py`, imports it (not a recurring path). No timer or hook calls it.

## Measurements (macOS Work Desktop, 3 runs, `/usr/bin/time -p`)

- Wall time 1.08 s, 1.11 s, 0.78 s; user 0.48–0.51 s. All three: `RESULT: 10 of 10 planted faults caught`, rc 0.
- Per run: 2 subprocess starts (from the imported selftests, not this file), 745 `open()` calls on 610 paths, most
  of them the selftests' own temp fixtures; no whole-store read (no ledger, control store or state store read).
- The pipeline_tests record says `"seconds": 0.3`; the measured 0.8–1.1 s is above it [measured]. That number
  only orders tests; it decides nothing.

## Findings

- **Module source re-read per mutation, polish.** `main` reads `<mod>.py` once for each of the 10 MUT rows
  (10 reads of 3 files, 4 + 3 + 3; the modules total 1,139,318 bytes, maturation.py the largest). A per-module
  cache would save 7 reads of a few ms on a check that runs about once a week. Not worth the touch (Test 1): listed only.
- **Unbroken baseline run per row, not waste.** Each row runs its test once unbroken and once broken. The unbroken run
  is what makes "NOT CAUGHT" mean something (a test already red would read as caught); the 10 baselines are distinct tests.
- No dead code, no second decider (the page-vs-MUT set check is the only decider of coverage), no unbounded growth
  (nothing is written), no gone requirement: all three pages still exist and the 10 rows match them.

Fixes: none. Tests before (= after, no change): the check itself 10 of 10 caught; `selftest_lint_reads_promise_breaks.py` PASS.

## NOT READ

The three target modules and their `selftest_*_reads.py` files were run, not read; their own waste belongs to their queue positions.
