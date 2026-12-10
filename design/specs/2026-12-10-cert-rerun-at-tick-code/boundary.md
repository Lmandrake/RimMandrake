# The zero-token certificate rerun stamps at the code the tick runs

Code: `src/RimMandrake/rimflow/maturation_dispatch.py` (`cert_rerun_launch`, `cert_rerun_unit`, `cert_rerun_worker`, the `cert-rerun --code` command, and the shared `_look_cal_lay`).
Tests: `src/RimMandrake/rimflow/selftest_cert_rerun_at_tick_code.py`.
Item: `RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_THREE`.

A certificate stamp is a build id: `judge_certificate.test_build` hashes a test's reads. The tick's clone (`~/rm/dispatch`) is a runner clone (`verified_pointer.py`) and runs the last-verified pointer's code under a newer HEAD. The rerun unit ran `certificate --run` in a pool clone at origin/main's code. When the build function changed between the pointer and origin/main, the unit stamped one id and the tick read another. On 2026-12-10, the pointer `b8c434fe05` hashed `version/evidence/red_seen.json` into WreckedMachines' `T_ONBOARDING_COMPLETE` and read `ed6d9423`, while origin/main's code (from `2d4624eca8`) skipped it and stamped `00947d43`. Seven bars read "ran on an older build" after every rerun, and the tick owed a form repair. The look calibration unit already lays the tick's code over its pool clone (`_look_cal_lay`); the rerun unit now does the same.

## ACCEPTS

- **a-tick-running-code.** The commit that `running_code` reads in the tick's clone (`fx["running_code"]`), or no commit when it cannot be read.

## DOES NOT SURVIVE

- **a-code-file-the-pointer-holds-absent.** `_look_cal_lay` lays only the code files that the pointer holds. A code file that HEAD adds and the pointer lacks stays in the pool clone, while the tick's overlay holds it absent. A test that declares such a file as a read hashes it in the unit and reads it missing in the tick.

## PROMISES

- **the-launch-hands-the-unit-the-tick-code.** `cert_rerun_launch` passes the tick's running code to the unit and books it as `run_code`. When no code is read, the unit starts as before, at its pool clone's HEAD.
- **the-unit-argv-carries-the-code.** `cert_rerun_unit` puts `--code <commit>` on the unit's command line when a code is given, and nothing when none is.
- **the-worker-stamps-at-the-tick-code-and-publishes-only-records.** `cert_rerun_worker` lays the code's code files (never a mod's own file) before `certificate --run` and the red-seen replay, puts the clone's own code back before its publish, and publishes only the test table (and `red_seen.json` after a replay). Its result names the code and how many files it laid. A failure puts the laid code back too.

## Offline simulation

Yes: `selftest_cert_rerun_at_tick_code.py` drives `cert_rerun_unit`, `cert_rerun_worker` and `cert_rerun_launch` with fake runners, a temp pool clone and the test process's own control store: zero tokens, zero games, no network.
