# Whole waste read: selftest_free_game_stopped.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 325.
Read all 153 lines at origin/main `77452f262a11e1a09582ccf7668de8ab7e8d3775` on 2026-12-16 on the Work Desktop (macOS).
Source SHA256: `611298e370aa42e5ea253f782396b37422a9a390bb59fa348172a1bbd6ea8c63`
(newest commit on the file: `098e07cf8f5a55e21f6b59a8ffdc887de7fef1e0`). This read replaces any light-pass report.

## Recurring caller

The light pass named "imported by another selftest". Confirmed: the only importer is
`src/RimMandrake/Utils/selftest_game_watch_tick.py:13`, which runs five `FreeGameStopped` cases with `.debug()`.
No timer, hook, landing gate or launch path imports or runs this file. The file runs only as a selftest
(`pipeline_tests.d/tests/Utils.selftest_free_game_stopped.py.json`, re-run when `game_watch_tick.py` or one of the other seven declared inputs changes, and in the nightly).
So no finding is significant. All findings are polish.

## Findings

- **Each idle stop starts one real rimflow CLI process. Wasteful, polish, listed.** `game_instance.stop` calls
  `bridge_refusal`, which runs `python3 rimflow/cli.py bridge idle --for "stop idle ArchSmall"` (`game_instance.py:792`).
  The test does not fake this call. Measured with cProfile over the whole class: 11.9 s total, 11.7 s of it in
  `select.poll` waiting for 10 such subprocesses (about 1.17 s each on macOS). Import alone takes 0.12 s.
  The pipeline record declares `seconds: 2`, which was measured elsewhere. That figure was not re-measured here.
  A fake would cut about 11 s per run on this machine, but it would change what the test exercises (the real bridge-idle refusal path).
  For that reason it is not a small fix, and the read did not make it.
- **The test fails on macOS on unchanged origin/main. The fault is in the test's environment, not in the code (pre-existing).** 5 of 7 cases fail
  (`FFFF.F.`), and `selftest_game_watch_tick.py` reads 6 of 8. Cause: the driver lock identity records
  `platform: wsl` with no `start`. `driver_lock.process_alive` reads `/proc/<pid>/stat`, which macOS does not have, and returns False.
  So `game_lock.mine("b")` reads the lock as "holder gone", and the faked `taskkill` assertion fails.
  "Driver lock held" therefore cannot be checked here. The macOS results are COULD NOT LOOK, not a code fault.
- No dead code, duplicate decider, unbounded growth or retired requirement found. Each test uses a
  `TemporaryDirectory`, which is deleted on exit. `test_an_inherited_driver_lock_stays_outside_the_test` asserts that nothing is left behind.

## Tests

Before: `python3 src/RimMandrake/Utils/selftest_free_game_stopped.py` gave rc=1, FAILED (failures=5), real 12.47 / 13.59 / 12.45 s
(3 runs). `selftest_game_watch_tick.py` gave rc=1, 6 of 8, real 5.53 s. No code changed, so there is no "after" run.

## NOT READ

The test on Linux/WSL, where the lock identity can be checked: COULD NOT LOOK on this machine.
The wall time of the `rimflow bridge idle` subprocess on Linux: not measured.
