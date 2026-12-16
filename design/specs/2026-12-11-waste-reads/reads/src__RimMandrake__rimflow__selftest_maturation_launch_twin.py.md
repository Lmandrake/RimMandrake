# Whole waste read: selftest_maturation_launch_twin.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 306.
Read all 171 lines (7,877 bytes) at origin/main `c833bb89c10a6fa59c301ec0dd638ddba7a1d0c5` on
2026-12-16 by detached waste worker w8 on the Work Desktop (macOS). Source SHA256:
`c1d9bc60c05fdc27cc6433bf001b297b11c716aba8865ddb30d66c86eb10450c`.

## Before the read

The file exists. The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1270`,
2026-12-02; no reads/ report or clean record after 2026-12-11 covers it, so this read was owed.
The newest source commit is `208feb7dbe` (2026-11-27).

## Callers

- No timer chain: `queue.json` records `timer_chain: []` for this file, and `grep` over `src` and
  `infrastructure` finds no `.timer`/`.service` reference.
- The one recurring caller is the `./publish` door: `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_maturation_launch_twin.py.json`
  runs it when a landing touches its inputs (itself, `maturation.py` and its imports, transitively, and
  `design/specs/2026-11-19-maturation-launch-twin/boundary.md`). That is a landing path, so a finding could be significant.
- No module imports it.

## Measurements

- Wall clock, 4 runs on this Mac: 0.35, 0.50, 0.24, 0.28 s (`/usr/bin/time -p`); door record says 0.3 s. All 11 checks PASS.
- Import of `maturation` (with its imports): 69 ms cumulative (`python3 -X importtime`), the main fixed cost. The import is needed by every check.
- Leaks: 0 `mat_twin_*` folders left in `$TMPDIR` after runs; 0 files changed in the clone (`git status`, `find -newer`).
  The test points `RM_DISPATCHER_STATE` at its temp folder before import, so `brief_dir()` and `detached_helper.runs_dir()`
  both resolve inside it; without that, `brief_dir()` on this Mac raises `OSError: [Errno 30] Read-only file system: '/mnt'`,
  which shows the isolation is load-bearing and works.

## Findings

- **Wasteful work: none significant.** `fresh_records()` rewrites 7 small JSON records 4 times per run (28 writes,
  inside the 0.24–0.50 s total); each test needs a known record set after the unreadable-folder test replaces the folder
  with a file, so the rewrites carry their own reason. Listed as polish only, no change.
- **Growth with no bound: none.** All writes go to one `mkdtemp` folder that `main()`'s `finally` removes (measured 0 left).
- **Dead code: none.** Every helper (`check`, `write_rec`, `fresh_records`, `status`, `Runner`, `fake_brief`, `briefs`)
  has at least one caller; the 5 tests map one-to-one to the boundary page's 5 promises.
- **Two deciders of one fact: none.** `status()` is a stand-in for `detached_helper.live_status` passed by argument,
  not a second decider in production code.
- **A requirement that is gone: none.** `launch_mod`'s `twins=` argument, `live_twins`, `_twins_reader` and `SEAL_MARK`
  all exist at the read sha and the checks exercise them.

Result: no significant finding, no code change.

## Tests

`python3 src/RimMandrake/rimflow/selftest_maturation_launch_twin.py`: PASS before (11/11); no change, so no after-run owed.

## NOT READ

- `maturation.py` and `detached_helper.py` themselves (the code under test) were read only at the functions named above.
- Door-run frequency (how many landings per day run this test): NOT MEASURED.
- Real systemd liveness (`live_status` on a real unit): COULD NOT LOOK on macOS (no systemd); the test does not reach it either.
