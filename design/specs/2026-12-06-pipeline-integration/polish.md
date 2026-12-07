# Polish: minor findings of the measurement (no ticket for any line)

- `src/RimMandrake/rimflow/conductor_measure.py` `entries`: a line `RESCUE PROPOSED: <ISO time> ...` has no `<time> — ` form,
  so it joins the entry above it and `kinds` counts no RESCUE PROPOSED (39 in the period). `measure.py` splits it out.
  risk: a count of log kinds by `conductor_measure.py kinds` reads 0 rescue proposals.
- The detached run records keep a remote run's end in `host_end.result`, not `result`, and a refused launch has no
  `result`, only `status: refused` and `why`. A reader of `result` alone reads 237 runs as "no result".
- A Codex job's `done.json` holds `run` as a Python repr text (`{'runner': 'codex', 'is_error': False, ...}`), not a
  JSON object, and no `state`; a Gemini job's holds `state`. One record, two shapes.
- The ledger writes seat CONDUCTOR for the Conductor window and for every helper. Only a missing `role_unit` marks the
  window's own act, and a timer that calls `rimflow` with no unit looks the same.
- A `DISPATCHER ESCALATION (restart:...:held_first)` line quotes the whole background command (some over 2 KB, with
  item names inside). A reader that takes the first item name on the line ties the line to the wrong item.
- `run_end_classes.jsonl` has 25 rows of class `quiet` that are `delivered: true`. record: the class word and the
  delivery disagree on these rows; read both fields.
- Some `NEEDS CONDUCTOR (work desktop door)` lines name an environment variable in capitals
  (`ANTHROPIC_DEFAULT_FABLE_MODEL`) where a reader expects an item. `measure.py` ties a line to an item only when the
  ledger knows the item.

## From the Codex review of design.md (2026-12-07), findings with no concrete case

- record: Codex could not audit `alarm_routes.json` and `components.json` (not given to it). The selftest
  `the_table_is_whole` checks that every kind a row names is in the kind list, and the kind list is measure.py's.
- record: "the fault needs live observation" had no field that a row could read; the clause is gone from the
  `fix-unknown-pilot` row (try 3 or more decides). A live-only defect still goes to the Test Pilot by `rimflow pilot`.
- record: a torn or corrupt journal line, and two writes in the same instant, are rare failures: the journal reads a
  bad line as COULD NOT LOOK, and every write holds the journal lock (boundary.md, DOES NOT SURVIVE).
- `src/RimMandrake/rimflow/handoff_record.py` `write`: a second `rimflow_close` (`ticket closed`, `done`, `to="nobody"`) on a reopened item repeats onto the first unsettled `nobody` record instead of writing a new record at the newer timestamp, so `try_of` does not reset `try` to 1 after the second close/reopen (339 items in the ledger have >= 2 closes, e.g. `OPS_TIMER_REPAIR_PRXC_XKGA`). risk: Episode 3's first failure routes as `try=3` (`fix-unknown-pilot`) instead of `try=1`. (Not touched here: `handoff_record.py` is already FLAGGED by `BENCH`.)
