# waste read 295 (light): src/RimMandrake/rimflow/selftest_seat_restart_reads.py

- source sha256: f22664e5ba4dd2960b3245a6413a197f4636d87d0caf69faf084e7758d3581a4
- origin/main sha: a9a8453d759d3a7767bd77431b295c5620ced43e
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: repo-wide grep for
  `selftest_seat_restart_reads` across `*.py` (no import or call site outside the file itself), and
  across `src/RimMandrake/Utils/systemd` and `infrastructure/*/` (hits only in ledger/outside-review
  logs and `pipeline_tests.d` test/boundary registration json, none of which invoke it as a module)
- file: 171 lines, offline selftest of `seat_restart.py`'s blind-reading promises (one test function per
  promise on `design/specs/2026-11-19-seat-restart-reads/boundary.md`)

## findings
- No dead code found. Every import (`json`, `os`, `shutil`, `sys`, `tempfile`, plus `contextlib`/`io`
  scoped inside `t_unreadable_schedule_is_not_empty`) is used; every top-level function is called from
  `main`'s test tuple; no unused parameters or constants.
- No polish lines: the file is already tight — four focused test functions, a shared `check`/`write`
  helper pair, straightforward env-var save/restore in the one test that mutates the environment.

## tests
- `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/rimflow/selftest_seat_restart_reads.py` — PASS, all
  checks `ok` (ran once; no change made, so no before/after pair needed).

NOT READ: did not re-read `seat_restart.py` itself or the boundary page it tests against (prior fresh
reads already cover `seat_restart.py`, 2026-11-27 and 2026-12-05 code_review clean marks cover this
file at an earlier sha, now superseded by this read).
