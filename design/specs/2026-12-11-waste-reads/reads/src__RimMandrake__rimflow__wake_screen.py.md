# Whole waste read: wake_screen.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 163.
Read all 144 lines at origin/main `8ecb37febdfaeb814040317d8dfc195bf6595b14` on 2026-12-16 on the
Work Desktop (macOS), by detached waste worker w8. Source SHA256:
`226339a8552796b55ba85cfe85de18b50847683ae50b6f534c0d283e86310cca`. The source's newest commit is
`1abe98d514b053c48a2ee6bc80f3cffb860ae1c0`.

## Before the read

No reads/ report covered this file. The newest clean records
(`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`) are dated 2026-12-05, before 2026-12-11;
the BENCH flag of 2026-12-05T02:44Z on this exact SHA256 (record cap hid the fifth row) stands as flagged
debt. This waste read neither clears the flag nor declares the component CLEAN.

## Callers

- No timer, landing or loop calls it. `grep` over `src/RimMandrake/Utils/systemd`, `infrastructure/`
  and `.claude/` found no reference.
- `src/RimMandrake/rimflow/roles/conductor_cards/restart.md:50`: a Conductor window runs it by hand at wake.
- `src/RimMandrake/rimflow/seat_restart.py:4307`: the compact wake prints its command as a pointer (does not run it).
- `src/RimMandrake/rimflow/selftest_wake_screen.py`: the selftest.

So no finding here can be significant under `src/RimMandrake/rimflow/roles/code_review.md` §Waste and rot:
the path runs about once per Conductor wake, by hand.

## Measurements

- Whole screen, real run in this clone: 2.02 s wall, 1.63 s user, 29 lines out, exit 0. Two sources read
  COULD NOT LOOK on this Mac, both environment causes, not code faults: `runs` (OSError, read-only `/mnt`:
  the detached-run record folder is a Linux path) and `pipe` (control.db not initialised in this clone).
  Their cost on the Linux seat is COULD NOT LOOK here.
- The eight sources run in parallel threads (`run_end_wake.state_block`) under one 45 s deadline
  (`DEADLINE_S`); each subprocess source is also killed at `run_end_wake.READER_S` = 18 s. No source is read twice.

## Findings

- **Wasteful work:** none found. Each source is read once; imports are lazy per source; `cap` is linear in its text.
- **Growth with no bound:** none in this file. The screen is bounded at `SCREEN_LINES` = 34 lines of at most
  `LINE_N` = 200 characters, his door words excepted by design. The sources' own stores (conductor records,
  told.jsonl, the ledger) are read by their owners: NOT READ here.
- **Dead code:** none. Every function is reached from `screen()` or `main()`; `SCREEN_LINES` and `LINE_N` are
  read by the selftest.
- **Two deciders of one fact:** none. The deadline 45 s here and `STATE_DEADLINE_S` = 20 s in `run_end_wake.py`
  are two budgets for two screens (this file passes its own), each with its named danger.
- **Requirement that is gone:** none found; the boundary page `design/specs/2026-12-04-conductor-review/boundary_wake_screen.md`
  and the restart card still name the screen.
- Polish, listed, no fix: `readers()` copies `W.default_readers()` into a dict to take three entries; the copy is
  three closures, no measurable cost.

## Tests

`python3 src/RimMandrake/rimflow/selftest_wake_screen.py`: PASS, 0 failures, 0.33 s. No code changed, so no after run.

## NOT READ

The source readers' own modules (`conductor_record.py`, `incident.py`, `answer_first.py`, `now.py`,
`owner_door.py`, `run_end_wake.py`) beyond the functions this file calls; their own queue positions own them.
The `runs` and `pipe` sources' cost on the Linux seat: COULD NOT LOOK from macOS.
