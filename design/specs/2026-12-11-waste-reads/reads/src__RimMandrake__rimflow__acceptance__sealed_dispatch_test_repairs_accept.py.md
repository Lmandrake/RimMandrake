# Whole waste read: sealed_dispatch_test_repairs_accept.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 352.
Read all 73 lines (2,889 bytes) at origin/main `5d12aad986a3bd97c52e3a337b302b3f7d88904c` on
2026-12-16 on the Work Desktop (macOS). Source SHA256:
`5541f5ccfb3c49539e3b471bdf348b81437940d4ec4dea78cb9bf8f67537bc74`. This hash equals the hash in the clean
record `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1437` (2026-12-05), so the source has not
changed since that review. The newest commit to the source is `30e70c75ba` (2026-12-03).

## Recurring caller

The light pass named the door pipeline check. This is correct. The `./publish` door runs the file as a
pipeline test (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.acceptance.sealed_dispatch_test_repairs_accept.py.json`,
60 s hang guard) only when a landing touches one of its 8 declared inputs (`selftest_list_dispatch.py`,
`selftest_whole_jobs.py`, `list_dispatch.py`, `codex_lane.py`, `model.py`, `mod_work.py`, `whole_jobs.py`,
`start_check.py`). No timer and no hook calls the file. No module imports the file. The door's record for
2026-12-03 to 2026-12-11 (`design/specs/2026-12-11-tests-earn-their-place/inputs/door_tests.json`) shows
264 runs and 0 failures for this file.

## Measurements

- Wall time, three runs on the Work Desktop (`/usr/bin/time -p`): 0.93 s, 0.50 s, 0.52 s real (cold first run).
- Subprocess starts per run: 0 (counted by wrapping `subprocess.Popen.__init__`).
- File opens per run: 33. 12 of these opens read the fixture
  `src/RimMandrake/rimflow/fixtures/settings/rimflow/list_dispatch.json`. The opens come from
  the imported `selftest_list_dispatch.py` cases, not from this file. They are that file's concern.
- Whole-store reads: 0. The whole-job case patches `model.read` to return `[]`, and the main
  function runs inside a `TemporaryDirectory` with a copied `os.environ`.

## Findings

No finding met the method's evidence bar.

- Wasteful work: none. The file runs one pause case two times (unchanged, then with a planted
  bypass) and one whole-job case one time. Each run is needed to prove the boundary page's two promises
  (`design/specs/2026-12-03-sealed-dispatch-test-repairs/boundary.md`).
- Growth with no bound: none. The file writes only inside a temporary directory, which is deleted on exit.
- Dead code: none. The file uses every import and calls every function from `main`.
- Two deciders of one fact: none.
- A requirement that is gone: none found. The planted guard string `if claude_hold:` still occurs exactly once
  in `list_dispatch._decide` (the run passed, and the run raises an error if the guard is missing).
- Polish, listed only: the planted mutation depends on the exact source text of `_decide`. If someone reformats
  `_decide`, the check fails with "Could not plant", not with a false PASS. This is the safe direction, so no fix
  was made.

## Tests

`python3 src/RimMandrake/rimflow/acceptance/sealed_dispatch_test_repairs_accept.py`: both checks PASS before
the read. No code was changed, so no after run and no fresh read were needed.

## NOT READ

The 4,405-line `selftest_list_dispatch.py` and the 1,837-line `selftest_whole_jobs.py` that this file drives
were not read. Those files have their own queue positions. The door's per-run time on Archmagi
(1258.5 s total over 264 runs in the record, about 4.8 s each) was not measured again here. The cause of the
difference from the 0.5 s Mac measurement is unknown.
