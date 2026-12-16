# Whole waste read: selftest_steering_context.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 321.
Read all 120 lines at origin/main `a0b4386c4213696120f9169a4f384548930f4b1e` on 2026-12-16, on the Work Desktop
(macOS). Source SHA256 before: `68db1065cf5999d51036eb1a967ff98227a697c3c036f778217c2b2424fb3794`; after the fix:
`2de80cb13b015e998118d9777d18953ae7116b9d45a22633351eb4fa02e27c72`. No earlier reads/ report covered this file.

## Recurring caller

The light pass named `selftest_steering_numbers.py` as its caller. That caller is a selftest:
`t_store_change_reaches_next_call` loads the `SteeringContext` class with five sibling classes and runs them.
The file is reached only from tests (that selftest, its pipeline_tests.d entry at `./publish`, and the nightly
list). No timer, landing hook, launch or loop path runs it, so no finding here is significant by the method; all
findings are polish or test defects.

## Measurements

- Wall time of the whole file, 3 runs, `/usr/bin/time -p`: 0.32 s, 0.30 s, 0.26 s before; 0.27 s, 0.21 s, 0.26 s
  after [measured]. Each test builds one temporary SQLite control store; no subprocess starts were seen in the source.
  Nothing to save.

## Findings

- **Test writes the live state folder, test defect, fixed.** `test_bundle_checkpoint_reads_store` staged
  `ended_transcript` and `context_reading`, but `bundle_resume_choice` also calls `DH.runs_dir()`, which runs
  `os.makedirs` on the real detached-runs state folder. On the Mac that folder is under `/mnt` and the test erred:
  `OSError: [Errno 30] Read-only file system: '/mnt'` (1 error in 6 tests, every run). On a Linux seat the selftest
  made a folder in the live state tree. The test now stages `LOC.DH.runs_dir` to the test's temporary folder.
  Before: `FAILED (errors=1)` on origin/main's copy; after: `OK`, 6 tests. What the test asserts is unchanged.
- No waste, dead code, second decider, unbounded growth or retired requirement found in the 120 lines.

## Tests before and after

- `python3 src/RimMandrake/rimflow/selftest_steering_context.py`: FAILED (errors=1) before, OK after.
- `python3 src/RimMandrake/rimflow/selftest_steering_numbers.py`: still fails after, now only on
  `selftest_steering_retries.SteeringRetries.test_calibration_tries_read_store`, which hits the same read-only `/mnt`
  path from a different file (outside this read; that file's own queue entry owns it).

## NOT READ

- The Linux behaviour of the old test (whether a folder was actually made in a seat's live state tree): COULD NOT
  LOOK on macOS; inferred from `detached_helper.runs_dir`'s source.
- The modules the test drives (`left_open_continue.py`, `modledger.py`, `control_settings.py`) were not read for
  waste here; they have their own queue entries.
