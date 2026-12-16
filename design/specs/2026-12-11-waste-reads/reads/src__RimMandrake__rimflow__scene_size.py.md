# Whole waste read: scene_size.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 111.
Read all 299 lines (13,897 bytes) at origin/main `fed48b2cf7e691e4349289a63527dbb607a0b470` on
2026-12-16, 08:32 PST, by detached waste worker w12 on the Work Desktop. Source SHA256:
`e12c3839143ec68a792a3d92e3d63fbdc6ceb26eef3bf7a6299aa7e256a3d7f3`; newest source commit
`4980c8dcdd1da6d0724ab2732145261fc90a8867`.

## Before the read

`git pull --rebase` succeeded; the file exists. The newest clean records were
`infrastructure/state/code_review/BENCH.jsonl:5612` (2026-11-28) and
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1242` (2026-11-24); no clean record or `reads/`
report dated after 2026-12-11 covered the file, and no flag names it. The read was owed.

## Recurring callers

- **Landing.** `publish_tree_checks.json:54` runs `scene_size_tree_check.py`, which calls `scene_size.main(["check"])`
  over every `design/concepts/*/version/test_table.json` (10 tables, 2.4 MB) at each `./publish`.
- **Launch.** `maturation.py:9157` calls `brief_lines(root, mod, tt)` once per in-game brief, for one mod.
  The queue's static timer chain reaches it through `rm-clone-return.timer` → `detached_helper.py` →
  `brief_commands.py` → `maturation.py`.

## Measurements (Work Desktop, macOS)

- Whole-tree check at the publish door: 0.69 s real, 0.54 s user, 106 MB max RSS (`/usr/bin/time -l`);
  exit 0, `10 table(s), 0 new oversized, 0 known`. The publish row budgets 1.5 s.
- Import: 6.5 ms cumulative (`python3 -X importtime`).
- cProfile of one `main(["check"])`: `script` (one `ast.parse`) 34 calls, `measure` 357, `span_ticks` 303,
  `owed` 10, `load_known` 1. File opens: 45 (10 tables + 1 known list + 34 scripts).
- A count from the tables: 34 entry scripts need a parse, and there are 34 unique scripts. Each script is parsed once per
  run (the `files` dictionary in `owed`), and the span memo is shared across the entries of one file. No store is
  read twice.

## Findings

- **Wasteful work: none significant.** Each script is parsed once, each table is read once, and the known list is read once.
  `check` and `owed` both call `live_tests(tt)` for each table, so there are 20 calls for 10 tables, 0.001 s cumulative.
  This is polish and was not changed.
- **Growth with no bound: none.** The module writes nothing.
- **Dead code: none found.** `span_ticks`, `FULL_LEFT`, `load_known`, `grown` and `brief_lines` each have a reached
  caller (selftest, `maturation.py:9157`, `main`). The wait name `_r6_tick_on` in `WAITS` is still defined
  at `src/RimMandrake/Pyrelands/validation.py:8155` and called at 8219 and 8231.
- **Two deciders: none found.** The full-list test (`kind == "live_full" or why_full_list`) appears twice, in
  `measure` and in `check`. Both are inside this file and give the same answer on every input. This is polish.
- **Requirement that is gone: listed, not fixed.** `scene_size_known.json` holds 16 entries from 2026-11-24.
  Measured today against the live tables: 9 now carry `cheaper_why`, 5 are no longer stage-6 live tests, and 2 are
  no longer oversized. So 0 of 16 still match (the run prints `0 known`). The docstring and
  the file say that `RIMMANDRAKE_SHRINK_OVERSIZED_SCENES_IN_EVERY_MOD_AFTER_PYRE` empties it. That ticket is
  open (blocked 2026-12-09), and no line retires the list. The fix is deleting the 16 entries, which is that
  ticket's act, so this read lists the finding and does not make the change.

## Tests

`python3 src/RimMandrake/rimflow/selftest_scene_size.py`: PASS before. No code changed, so no run after was owed.

## Fixes

None.

## NOT READ

- `selftest_scene_size.py` (queue position 299) and `scene_size_tree_check.py` were read only as callers.
  Their own waste reads are separate entries.
- Linux timer cadence and enabled units were not checked (macOS: no systemd). How often the brief path fires is
  COULD NOT LOOK. Its cost per call is bounded by the one-mod measurement above.
- The brief path was not timed apart. Its cost is a part of the whole-tree run, which reads one table, not ten.
