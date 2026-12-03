# WB-cause-RIMMANDRAKE-SEND-PIPELINE-TICKETS-TO-STEVEDESKTOP-FIRST-IT-SAT-IDLE-20261203-120030

State: complete (2026-12-03 5:28 AM PST); the member closed at 12b65b23c24d.

One member: RIMMANDRAKE_ADMIT_LIVE_MOD_TESTS_STEVEDESKTOP_GAMES_SAT_IDLE, reopened by rm-deadman (its promise read
`testq/tick.log` 22682 s old). Class: REAL, a tool fault in the promise. The admit work of 9bf89c1846 stands.

## Group 1: the promise's reading (done)

- Cause: `tick.log` is testq's event log. It is written only when a job runs or an ingest happens. With game work paused,
  it was quiet from 9:30 PM to 3:48 AM PST, while testq-tick.timer ran every 60 s (Archmagi user journal) and wrote
  `steward.json` on each tick.
- 12b65b23c2: `deadman_check.MOVED_READINGS` makes rm-deadman read a `tick.log` promise from `steward.json` instead.
  The new case in `selftest_deadman_check.py` was red on the parent and reads 0 failure(s) after. The longest gap between
  two tick ends was 2037 s (2026-11-19 to 2026-12-03).
- Fresh read: none owed. Both files are FLAGGED (`fresh_reader.py` printed "No paths need a fresh read").
- Close: f7ec1042bc. The promise is now `unit=testq-tick.timer reading=.../testq/steward.json max_age=6h`, with
  `--ring-class tool-fault`.
- Lesson: added to `infrastructure/state/lessons/20261128T005018Z-BENCH-live-reading-must-be-heartbeat.md`.
