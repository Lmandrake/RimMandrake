# Whole waste read: conductor_record.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 138.
Read all 219 lines (9,616 bytes) at origin/main `e308614b0be596be992265a2644286c0784d1467` on 2026-12-16 on the Work Desktop (macOS).
Source SHA256: `5cfaeb722ac658536b0a50a0af3664edc2a8e0d9e95b374b884e87289316592f`.

## Before the read

The file exists. No report in `reads/` covered it. Its newest review evidence is the flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:390` (2026-12-05, Pacific formatting under TZ=UTC; already repaired
and tested in `selftest_wake_screen.py`). The clean record at `OUTSIDE_REVIEWER.jsonl:2538` names the pipeline-files
page, not this source. Newest source commit: `498953f062` (the store keeps a record whole; the list cuts where it shows).

## Callers

- `seat_restart.py::_wake_records` calls `newest(5)` once per compact Conductor wake (`_compact_conductor_wake`), one per window start.
- `wake_screen.py::_records` calls `newest_rows(5)` once per wake screen.
- Queue timer chain: `rm-clone-return.timer` → `detached_helper.py return --all` → `cli.py` → `seat_restart.py` → this file.
  That chain only imports this module (seat_restart imports it lazily inside `_wake_records`), and `return --all` does not
  run the wake. So no timer, landing, launch or loop path runs this code. Measured by reading the call sites. Enabled timers on
  SteveDesktop: NOT READ (macOS, no systemd).

## Findings

- **Wasteful work, ledger tail parse, listed, not significant.** `ledger_decisions` reads at most 1 MiB from the end of each
  of BENCH.jsonl (43,072,649 bytes) and OWNER.jsonl (10,850,969 bytes). It parses 2,419 lines and renders 707 rows to show 5.
  Measured: 16 ms for one `ledger_decisions` call; 145 ms for one whole cold `newest(5)`, imports included. The tail covers 2026-12-14 to now on BENCH and 2026-12-07 to now on OWNER.
  The read is bounded by `LEDGER_TAIL`, so it does not grow with the ledger. It runs once per wake, so the saving from rendering only the newest rows is under 16 ms per wake.
- **Growth with no bound, `sys.path` insert per call, polish.** `records_path()` inserts `~/dev/Lodestar/bin/lib` into
  `sys.path` on each call when `RM_CONDUCTOR_RECORDS` is unset. Measured: 2 entries on the first `newest()` call and 1 more per call after (11 after 10 calls).
  Every caller is a short-lived process that calls it once or twice, so the growth ends with the process. Not fixed.
- **Dead code:** none found. `_cut` (ledger rows) and `_show` (hand records) both have callers. Their cut texts differ by design (the ledger row has no `--full` route).
- **Two deciders of one fact:** none found in this file. `seat_restart.WAKE_RECORD_N` (400) cuts the rendered line after this file's `FIELD_N` (600) per-field cut.
  These are two different cuts (line and field), each with its own marker.
- **Requirement that is gone:** none. `MACHINE_WHY` prefixes still match live writers: `detached_helper.py` writes notes with a "detached run" or "detached launch" reason, and the findings judge writes "findings judge".

## Tests

The file has no selftest of its own. `python3 src/RimMandrake/rimflow/selftest_wake_screen.py` covers it: PASS, 0 failures (before; no code changed, so no after run).
`selftest_live_kinds.py` (PASS, 30 tests, 27 planted faults caught) and `selftest_handoff_record_incident.py` (ALL PASS) also passed.
Their runs finished after the 120 s tool limit, in the background.

## NOT READ

The size and growth rate of the live hand-records store (`<agent storage root>/rimmandrake/conductor/records.jsonl`): it does not exist
on the Work Desktop, and `read()` loads it whole. Its size on the Conductor's machine: COULD NOT LOOK from here. The Conductor's wake path and the
real records were not exercised live.
