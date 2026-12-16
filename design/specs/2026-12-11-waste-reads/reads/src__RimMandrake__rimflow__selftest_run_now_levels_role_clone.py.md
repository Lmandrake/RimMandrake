# Whole waste read: selftest_run_now_levels_role_clone.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 319.
Read all 155 lines at origin/main `6816d13658dafcf699cb78a0b642fbdd7300cccb` on 2026-12-16. Source SHA256:
`73968141e32009a2f8086ab843ef11eb9c2e725824f57c75ba9de3f748d07ee1` (newest commit touching it
`907198bc0d034f00e68fcd37b3f05e70e53bf0ff`). Replaces any light-pass report for this file.

## Recurring caller

The light pass named "run by another selftest". Confirmed: the only caller is
`src/RimMandrake/rimflow/selftest_role_clone_level.py::t_a_run_now_on_a_concept_the_clone_lacks_levels_it_first`,
which runs this file whole as a subprocess. Both selftests are also registered with the publish door
(`src/RimMandrake/Utils/pipeline_tests.d/tests/`), and both are listed in the nightly and door-test inputs of
`design/specs/2026-12-11-tests-earn-their-place/`. No timer, hook, unit or production module imports it.
It runs on test paths only: there is no recurring production path, so every finding below is polish.

## Measurements

- Wall time of the whole file, 3 runs on the Work Desktop: 0.12 s, 0.10 s, 0.13 s real; 5 tests, 0 failed.
  It starts no subprocess (the runner and the leveller are fakes), and it reads one fixture file
  (`rimflow/fixtures/settings/rimflow/dispatcher_schedule.json`) once for each of 3 `schedule()` calls.
- The registered door estimate is 2 s, which is about 16 times the measured run.

## Findings (all polish)

- **Duplicate run at the door, polish, listed.** When a change touches both this file's and
  `selftest_role_clone_level.py`'s declared reads, the door runs this file twice: once on its own and once
  inside the parent's subprocess. Measured cost of the repeat: about 0.1 s plus one interpreter start. This is
  not worth a touch.
- **Fixture re-read, polish, listed.** `schedule()` parses the same fixture JSON 3 times in each run. Each
  parse takes well under the 0.1 s of the whole run. Not worth a touch.
- **Obscure fake return code, polish, listed.** In `t_sync_runs_seat_sync_on_the_clone`, the fake runner
  returns `got and len(got) - 1` as its returncode. After the append this value is always 0, so `0` would say
  the same thing more plainly. Behaviour is correct.

No dead code, duplicate decider, unbounded growth or retired requirement was found. The temp dir is removed
in `main()`'s `finally`, so the file leaves nothing behind on disk.

## Tests

`python3 src/RimMandrake/rimflow/selftest_run_now_levels_role_clone.py`: 5 tests, 0 failed (no change made).
`python3 src/RimMandrake/rimflow/selftest_role_clone_level.py` (the caller): passed its run here, 36 s real.

## Not read

`role_launch.py` and `role_clones.py`, the code under test, were not re-read here (`role_clones.py` has its own
report in this folder). Fixes: none.
