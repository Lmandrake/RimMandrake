# Whole waste read: selftest_failed_before_reads.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 216.
Read all 449 lines (27,059 bytes) at origin/main `1848a7e8f8b25af3d3c811498aa205ff1e9e45db` on
2026-12-16 on the Work Desktop (macOS), by detached waste worker w3. Source SHA256:
`7bc619ae76bccaeeafa53a032d1d035937e30569fdf46fa24a2b7a7d7579a47b`.

## Before the read

The file exists. The old clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3536`
(2026-12-07). The flag at `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:56` (2026-12-07)
remains debt; this read neither clears the flag nor declares the file CLEAN. No `reads/` report and no
clean record after 2026-12-11 covered the file. The newest commit on the file is `d3bb5b7db7`.

## Callers

The queue records no timer chain for this file. The callers are:

- `./publish`, through `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_failed_before_reads.py.json`
  (budget 0.2 s). This is a landing path.
- `selftest_maturation_hands.py::clock_main`, which imports this module and runs two of its tests by `--only`.
- `acceptance/lint_reads_failed_before_breaks_accept.py`, which plants 13 faults and runs each promise test by `--only`.
- `boundary_check.py`, through `src/RimMandrake/Utils/boundary_pages.d/2026-11-19-failed-before-reads.boundary.md.json`.

## Findings

- **Repeated section run, wasteful, polish (listed, not fixed).** The three tests that use `_hands_cases`
  (`t_lane_whole_job_of_a_direct_line_is_no_hand_run`, `t_resumed_run_is_no_hand_run`, `t_rm_attempt_marker_is_no_run`)
  each re-import `selftest_maturation_hands` and run its whole `lane_and_resume` section. A full run does 3 section
  runs and 3 imports where 1 would serve. Measured: 0.0024–0.0029 s per section run, about 6 ms per full run in total.
  The full selftest took 0.13–0.18 s on warm runs (0.52 s on a cold first run), inside its 0.2 s budget on warm runs.
  The repeated run is deliberate: the acceptance lint loads a planted module before each single `--only` test, so one
  shared section result would hide a planted fault from the other tests. The saving is too small to justify that risk. Polish.
- **Temp-dir growth: none.** Every fixture uses `tempfile.mkdtemp` with `shutil.rmtree` in `finally`, and environment
  variables are restored. Measured: 3,337 entries in the system temp dir before and after a full run, a difference of 0.
- **Dead code, two deciders, retired requirement: none found.** The 13 tests in `main` match the 13 MUT lines of the
  acceptance lint, and each one is caught. `_hands_done`/`_hands_site` are used by 3 tests each.
- **Unbounded growth: none.** All writes go to per-test temp dirs, and the test deletes them.

## Tests

No code changed, so before and after are the same run:
`python3 src/RimMandrake/rimflow/selftest_failed_before_reads.py` → `PASS selftest_failed_before_reads`, rc 0 (twice);
`python3 src/RimMandrake/rimflow/acceptance/lint_reads_failed_before_breaks_accept.py` → `RESULT: 13 of 13 planted faults caught`, rc 0.

## NOT READ

The modules under test (`maturation_hands.py`, `maturation_autonomy.py`, `coverage_judge.py`, `run_void.py`) and the
body of `selftest_maturation_hands.py::lane_and_resume_main` were not read; they have their own queue entries.
The run time under `./publish` on the Linux seats was not measured here (COULD NOT LOOK from the Mac).
