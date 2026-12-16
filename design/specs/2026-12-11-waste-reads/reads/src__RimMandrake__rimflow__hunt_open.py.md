# Whole waste read: hunt_open.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 175.
Read all 73 lines (4,047 bytes) at origin/main `1abeee41e381e9281b1caa8a04affbcc7e7e07c7` on
2026-12-16 (09:24 PST), by detached waste worker w5 on the Work Desktop. Source SHA256:
`f1cae958b914a6598bea9ecd6dd1d04c5ddf69fe548f13ac9f86ec5eb29df977`.

## Before the read

No `reads/` report covered this file. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3434`, 2026-12-07, at an older source hash
(`3f13a422…`). The later flag at `infrastructure/state/code_review/flags/BENCH.jsonl:540` (2026-12-07,
hash `f1cae958…`, the current source) remains debt; this waste read neither clears the flag nor declares
the component CLEAN. The source's newest commit is `aa6cc84226` (2026-12-07).

## Callers

The queue's static timer chain is `rm-clone-return.timer` → `rm-clone-return.service` →
`detached_helper.py` → `brief_commands.py` → `maturation.py` → `hunt_open.py`. The last link is prose,
not a call: `maturation.py:3060` names `hunt_open.py` inside the builder brief text, and
`scene_verdicts.py:266` builds a suggested command line for the Conductor. Neither imports nor runs it.
No timer, service or loop executes `hunt_open.py` [measured: grep of `src/` and `infrastructure/`].
The only runners are a builder or the Conductor typing the command, and the tests
(`selftest_live_kinds.py::t_hunt_open_tells_both`,
`selftest_handoff_record_writers.py::t_maturation_dispatch_rescue_and_build_provider_shadow_and_match_census`,
`design/specs/2026-11-23-three-test-kinds/accept_exit_reader_kinds.py`).

Use rate: the ledger shards hold 15 events whose text carries `HUNT OPENED`, from 2026-11-24 to
2026-12-13 (13 in `BENCH.jsonl`, 2 in `OWNER.jsonl`) [measured], about one hunt every 1.3 days.

## Findings

No finding is significant: the file is on no timer, landing, launch or loop path, so no saving recurs.

- **Wasteful work: none significant.** One invocation imports `detached_helper` and `handoff_record`
  (process wall time 0.05–0.07 s over three runs [measured]), writes one hand-off record, appends one
  Conductor log line at most, and runs one `cli.py note --publish` subprocess. Each step is needed for the
  promise "both written"; nothing is read twice.
- **Growth with no bound: none.** It appends one record and at most one log line per hunt; the stores
  belong to `handoff_record.py` and `detached_helper.conductor_line`, which own their own retention.
- **Dead code: none.** `FIELDS`, the `runner` seam (used by `t_hunt_open_tells_both`), the
  `RM_HUNT_OPEN_NO_NOTE` switch (used by the writer census test) and every exit code (0, 2, 3, 4) have a
  reader or test.
- **Two deciders of one fact: polish only.** `scene_verdicts.py:41` `HUNT_PARTS` repeats `FIELDS` by
  hand, with a comment naming this file. A drift would make the Conductor command suggestion name a wrong
  flag, which argparse refuses at once (exit 2, nothing written). Listed, not fixed.
- **Requirement that is gone: none.** The owner's 2026-11-23 ruling (standing_rulings.md §Live tests have
  three kinds, section 5) still stands, and the builder brief still names this command.
- **Polish, listed:** `a.item.strip()` is computed six times; the 4-exit print at line 62 uses the unstripped
  `a.item`. Neither costs anything measurable.

## Tests

Before (no change made, so before = after): `t_hunt_open_tells_both` PASS (0.02 s);
`t_maturation_dispatch_rescue_and_build_provider_shadow_and_match_census` PASS;
`accept_exit_reader_kinds.py` PASS (0 failed). Whole-file runs: `selftest_live_kinds.py` exit 0;
`selftest_handoff_record_writers.py` exit 1 with `FAILED: small_table1_writers_shadow_and_match_census,
a_live_writer_writes_no_old_line_off_the_conductor_live`. Neither failing test runs hunt_open.py, and this
clone held unchanged origin/main source, so both failures are pre-existing; not attributed here.

## NOT READ

`handoff_record.shadow_write` and `detached_helper.conductor_line` were read only at their entry points, not
whole (they have their own queue positions). `cli.py note --publish` was not run live. No hunt was opened.
