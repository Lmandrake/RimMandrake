# Whole waste read: lint_def_existence.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 142.
Read all 194 lines (8,826 bytes) at origin/main `c1092ec476da8a5b8db598ff2b12b38ce6f01afe` on
2026-12-16 by detached worker w6 on the Work Desktop (macOS). Source SHA256 read:
`9ba4d3cf05f0a3dc6121734ebce8c5263b6de4d68db0d897084f6246f27cb8d1`; after the fix:
`4ec38fee7a299a3d53713555075e8159030fbbcd1dbbeb5553de97a16bc53c57`.

## Before the read

The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:2384` (2026-12-05, the
pipeline-files row) and the outside reviewer's 2026-12-13 scan of the boundary page reported CLEAN but did not
apply the waste-and-rot method to this file; the 2026-12-04 flag at `infrastructure/state/code_review/flags/BENCH.jsonl:285`
remains. No `reads/` report covered the file. The read was owed.

## Recurring callers

- `./publish` tree check: `src/RimMandrake/Utils/publish_tree_checks.json:60` runs the whole-tree lint (declared 7.5 s)
  when a `src/*.py`, `skills/*.py` or the baseline changes; the tip check runs the same row.
- `style_door.py::def_dump` calls `lint(only=changed)` on every landing (changed files only).
- Static timer chain from queue.json: `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` →
  `guiding_prose.py` → `publish.py` → `style_door.py` → this file. Enabled timers were not measured (no systemd here).

## Measured findings

- **Regex over every scanned file, wasteful, fixed.** The whole-tree run reads 5,753 `.py` files (99,252,266 bytes)
  under `src/` and `skills/`; 148 match the `READS` prefilter and 105 read the dump. The `READS` regex itself took
  3.54 s of the run on this machine (file reads alone 4.05 s). Each `READS` alternative holds a fixed literal, so a
  plain substring test over the six literals now gates the regex: 0.28 s for the same 148 hits, identical per-file
  results over all 5,753 files. Three whole runs before: 9.36, 10.14, 9.03 s; after: 3.15, 3.79, 2.44 s; both print
  `def dump lint: 0 file(s) refused`, readers 105 both. New test
  `t_the_lint_runs_its_regex_only_on_files_that_name_the_dump` in `selftest_game_defs.py`: 6 regex searches on the
  old code (FAIL), 1 on the new (PASS).
- **Stale baseline allowances, rot, listed.** 39 of 139 entries in `lint_def_existence.baseline.json` name a file that
  exists but no longer reads the dump (e.g. `src/RimMandrake/RimDefDump/validation.py`,
  `src/RimMandrake/FlowWorks/northstar/player_missions.py`); 0 name a missing file; 1 also asks the accessor now.
  A stale allowance lets the file go back to a direct lookup unrefused. Not fixed: pruning changes what the check
  admits, so it is not a small fix; the lint has no stale-entry check.
- **Dead public function, polish, listed.** `asks_accessor(source)` (lines 105–112) has 0 callers in `src/` or
  `skills/`; only `could_not_look_allowlist.json:405,1700` names it. `_inspect` does the same work. Removing it needs
  the two allowlist rows removed in the same landing.

No growth without bound (the lint keeps no state), no second decider (`style_door.py` reuses `scanned` and `lint`),
and no retired requirement was found.

## Tests

`python3 src/RimMandrake/Utils/selftest_game_defs.py`: before `PASS: 49 check(s), 0 failure(s)` (18.1 s); with the new
test on old code `FAIL: 50 check(s), 1 failure(s)`; after the fix `PASS: 50 check(s), 0 failure(s)` (13.6 s).

## NOT READ

Timings on the Linux seats and SteveDesktop (where publish runs most): COULD NOT LOOK from this Mac. Whether
`rm-clone-return.timer` is enabled: COULD NOT LOOK (no systemd). The 39 stale baseline entries were found by this
lint's own reader, not reviewed one by one for a still-wanted reason.
