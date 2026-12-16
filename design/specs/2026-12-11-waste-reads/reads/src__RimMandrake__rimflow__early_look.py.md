# Whole waste read: early_look.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 89.
Read all 365 lines (18,196 bytes) at origin/main `3278bb2fbf9d7a3e03373dac993b445f9b990b9f` on
2026-12-16, by detached waste worker w8 on the Work Desktop. Source SHA256 before the read:
`3869187224c8054ce23dc18e66b7daf7cf5c0b549265ce60d0435ecf83e17cf7`; after the fix:
`baece6634e79ac5fb8505a62d7dad30d7ec3edce4e5a05fec3426fe53d4c0d3b`.

## Before the read

The newest clean record of the file was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:113`, 2026-11-30,
before the rule date, so the read was still owed. The later flag at `infrastructure/state/code_review/flags/BENCH.jsonl:433`
(2026-12-05, the unmark parser) remains debt. This read does not clear that flag or declare the component CLEAN.
The source's newest commit was `237d7542debccd98efe9d29d1b413d163e1b238f`.

## Recurring callers

- The queue's static timer chain: `rm-clone-return.timer` → `detached_helper.py` → `brief_commands.py` →
  `maturation.py` (`early_look_lines` in every offline-build and in-game brief; `open_fix_set` per in-game decision).
- `rm-maturation-page.service` → `maturation_nonmod.py` (`ready_rows` over all mods) and `maturation_now.py`
  (`early_look_fault_lines` → `page_lines` per mod).
- The CLI (`mark`, `unmark`, `skip`, `looked`, `resolve`, `status`) is run by hand: its waste would be polish.

## Measured findings

- **Store reads per call, wasteful: none found.** Counted by wrapping `builtins.open` over the live tree of 19 mods
  with a stage record. `ready_rows` read 19 stage records, 13 plan.md files and 4 early-look records: each store at
  most once per mod, in 0.011 s. `page_lines` over 19 mods read 19 stage records and 19 records in 0.0014 s.
  `status` read each of the three files once per mod, in 0.0048 s. `python3 -X importtime` gives an import of 8.0 ms,
  3.6 ms of it `zoneinfo`. No subprocess is started, and no value is rebuilt inside a loop.
- **Two deciders of a record time, duplicate-decider, fixed.** `ready_rows` parsed the record's `at` with its own
  `fromisoformat(...).timestamp()`, while `_instant` (the reader of the fault times) reads a zoneless time as UTC.
  With input `"2026-11-30T09:00:00"` under `TZ=America/Los_Angeles`, the old code gave 1796058000.0 and `_instant`
  gave 1796029200.0, eight hours apart. That `at` orders the "Ready for his review" rows on the Maturation page.
  The row now takes `_instant(at) or 0`. For every time with a zone (all 5 live records carry `Z` or `+00:00`) and
  for an unreadable or absent time (0 before and after), the result is unchanged.
  `t_a_ready_row_reads_its_time_by_the_one_decider` failed on the old code with the numbers above and passes on the
  new. The promise was added to `design/specs/2026-11-30-early-look/boundary.md`.

## Other categories

- **Growth with no bound: none.** `answer` rewrites one small record per version (the largest live one is 2,262 bytes,
  WreckedMachines); the `faults` list grows only by his named faults.
- **Dead code: none.** Every public function has a caller (grep over `src` for `EL.<name>` and `mark_lines`):
  `save_lines` and `findings_lines` from maturation.py, `open_faults`, `record_for` and `pac` from `open_fix_set`,
  `ready_rows` from maturation_nonmod.py, `page_lines` from maturation_now.py, `set_mark`, `answer` and `main` from
  the selftests and CLI. `RM_EARLY_LOOK_ROOT` is read by selftest_batch_fix.py.
- **A requirement that is gone: none.** `all_faults` still converts a look written before the `faults` list existed:
  the live WreckedMachines record has `looked` without `faults`, so that old shape is still read.

## Tests

Before the fix: `selftest_early_look.py` PASS (0 failed), `selftest_batch_fix.py` 22 of 22. The new test failed on the
old code. After the fix: `selftest_early_look.py` PASS (0 failed, 46 PASS lines), `selftest_batch_fix.py` 22 of 22,
`Utils/selftest_maturation_nonmod.py` ALL PASS (30).

## NOT READ

The timer cadence and the enabled state of `rm-clone-return.timer` and `rm-maturation-page.service`: COULD NOT LOOK on
macOS (no systemd). The per-firing cost is the per-call figures above, taken on the Mac's tree, not on the Linux timer
host. The 2026-12-05 flag's unmark parser was not re-judged.
