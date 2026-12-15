# BOUNDARY: the bridge split record, Design Version 0.1.0

Code: `write_split_row`, `_split_cats` and `_split_at_exit` in `src/RimMandrake/Utils/rimbridge_client.py`. Tests: the
case `split_record` of `src/RimMandrake/Utils/selftest_shared_advance.py`; each promise below is one check of the same
name. Line `RIMMANDRAKE_MEASURE_WHERE_LIVE_TEST_TIME_GOES_AND_CUT_THE`.

## Why

The exit report of every bridge client process (`[bridge split] ... load / ticks / reads / other / outside calls`) went
to stderr only. A driver that sent its output to a file, or kept only a tail, lost it. Measured on 2026-12-14
(`design/RimMandrake/live_test_time_2026-12-14.md` §1): of 328 run-hours of live-testing runs in 7 days, 82 hours were
live calls whose transcript holds no split line, so where that time went (game clock, staging, the driver's own Python)
could not be read. The per-call evidence log (`bridge_calls.jsonl`) holds the same facts, but its 20 MB bound keeps only
the last 1 to 6 hours.

## The row

One JSON line per bridge client process that made at least one call, written at the process's exit, in
`<data root>/scratch/bridge_split.jsonl` (`rm_win` under Windows python, `rm_str` under WSL). Fields: `t` (the end, UTC),
`started`, `script` (the basename of `sys.argv[0]`), `argv` (its first six arguments, each cut to 80 characters), `game`
(`RM_GAME_INSTANCE`), `unit` (`RM_DETACHED_UNIT`), `wall`, `load`, `ticks`, `reads`, `other`, `outside` (seconds, the
categories of the printed split), `calls`, and `top` (the eight costliest tools: name, calls, seconds).
`RIMBRIDGE_SPLIT_LOG` names another path; an empty value turns the record off.

## PROMISES (each one is owed a check of the same name)

- **a-process-with-no-call-writes-no-row.**
- **each-process-that-called-writes-one-row-of-its-split.** Written even when `RM_BRIDGE_SPLIT=0` silences the print.
- **the-log-is-bounded-by-one-rotation.** Past 20 MB the file moves to `.1` before the next row. Danger: a log with no
  bound fills the data disk.
- **a-row-that-cannot-be-written-never-raises.** A record is never a crash at a process's exit.
- **an-empty-variable-turns-the-record-off.**
- **a-selftest-writes-to-the-default-record-never.** A process whose script name starts with `selftest` writes a row
  only to a path that `RIMBRIDGE_SPLIT_LOG` names: its calls are played by a fake and would read as live time.

## DOES NOT SURVIVE (not promised)

- A process killed without its exit handlers (`SIGKILL`, a Windows task kill) writes no row.
- A process that runs several sessions writes one row for all of them.

Offline simulation: yes. The row is a pure function of the process's call counters and the clock; the selftest fills the
counters by hand.
