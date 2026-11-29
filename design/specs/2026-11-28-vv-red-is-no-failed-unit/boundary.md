# BOUNDARY: the vv matrix clock's exit code and its red alarm, Design Version 0.1.0

Code: `main` in `src/RimMandrake/Utils/vv_matrix_clock.py` (its exit code) and `vv_matrix_reading` in
`src/RimMandrake/Utils/ops_watch.py` (the point `testing.vv_matrix_red`, alarm rule `VV_MATRIX_RED` in
`src/RimMandrake/Utils/ops_watch_rules.json`, item `OPS_VV_MATRIX_REPAIR`). Item: `OPS_TIMER_REPAIR_PRXC_XKGA` (class
guard). Written Sat 2026-11-28. Each promise has a test of its name in
`src/RimMandrake/Utils/selftest_vv_red_is_no_failed_unit.py`. The clock keeps no state between runs but its one
reading, so the page has no LIFE CYCLES.

Why the page exists: on 2026-11-28 at 03:31 PST `rm-vv-matrix.service` exited 1 on a measured `VERDICT: FAIL`. An
AUTHORED source-regex test sat red for 2.6 h between two commits, and the 02:40 run took its checkout inside that gap.
systemd marked the unit failed. ops_watch read `timers.failed_units` = 1, and the `TIMER_FAILED` alarm reopened the
timer-repair item and sent a timer fixer to a code red. The nightly sweep's unit ends 0 on a red night for the same
reason: a red verdict is a test red, not a broken timer.

## ACCEPTS (the only inputs this is built for)

- **a-matrix-that-prints-its-verdict.** `vv_shipped_matrix.py` prints `VERDICT: PASS` or `VERDICT: FAIL` as a line
  start, with each FAIL reason indented below it. `vv_laws.py prove` prints a line that starts `laws proven: `.
- **the-one-reading.** ops_watch reads the path `vv_matrix_clock.reading_path()` names, the one file the clock writes.

## DOES NOT SURVIVE (not promised)

- **a-stale-reading.** A FAIL reading stays red until the next run, also when the red is already fixed at HEAD. The
  reading's age is the clock's `--live` promise, read by the deadman.
- **a-verdict-the-matrix-did-not-mean.** A `VERDICT:` line that the matrix printed by mistake counts as its answer.
- **a-test-red-and-a-proof-crash-in-one-run.** A matrix FAIL on a Sunday whose law proof printed no line reads
  `testing.vv_matrix_red` UNMEASURED, not 1 (`ops_watch.py` `vv_matrix_reading`). The clock exits non-zero and
  TIMER_FAILED fires; the red is in the reading, but not on its own alarm until the next run.

## PROMISES (each one is owed a test of the same name)

- **a-red-verdict-ends-the-unit-0.** When the matrix printed a VERDICT (PASS or FAIL), and with `--prove` the proof
  printed its line, the clock exits 0. The red is in the reading (`matrix_verdict`, `matrix_why`, `prove_rc`).
- **no-answer-still-fails-the-unit.** A matrix with no VERDICT line (a crash, a time-out at 124) exits with its exit
  code, or 3 when that was 0. A proof with no line does the same. A clock that could not answer is a failed unit.
- **the-red-reaches-its-own-alarm.** `testing.vv_matrix_red` reads 1 for a FAIL verdict or a proof with a line and a
  non-zero exit, with the reasons in `said`, and 0 for a PASS. No reading, a torn reading or an UNMEASURED verdict
  reads UNMEASURED, never 0. One alarm rule files it under its own item, never `OPS_TIMER_REPAIR`.
