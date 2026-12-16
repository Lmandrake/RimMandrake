# Whole waste read: tests_name_their_part.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 64.
Read all 565 lines (27,256 bytes) at origin/main `5613675147936b0e1f6f236a01247e394f836c9b` on 2026-12-16
by detached waste worker w2 (BENCH seat, Work Desktop, macOS). Source SHA256 before the repair:
`156ce3e5fac00b189ce2fd5cbdda8ef019b647c41d02e03e3a813d03cc15746f`; after:
`2f1d74e404cad6452875c7d884b4c46733648407dfcfaf3a65bb27c25e9768c2`.

## Before the read

The file exists on origin/main. No `reads/` report covered it. The newest review record of this source is the
flag at `infrastructure/state/code_review/flags/BENCH.jsonl:378` (2026-12-05); no clean record dated after
2026-12-11 names it. The flag remains debt; this historical waste read neither clears it nor declares the file CLEAN.

## Recurring callers

- **Landing:** `src/RimMandrake/Utils/publish_tree_checks.json:61` runs `tests_name_their_part.py check` as a
  `./publish` tree check. This is the significant path.
- **Edit hook:** `.claude/hooks/declaration_names_part.py` runs `check(root, None, [rel])` on each Write or Edit of a
  declaration file (one file, no base: two of the three git calls below never ran there).
- **Filing:** `cli.py:2192` calls `ticket_fault` on each `file`/`spawn` (regex only, no I/O).
- **Generators:** `src/RimMandrake/Utils/shared_lists.py:249` calls `refuse_rows` before it writes a pipeline row.
- **Preflight:** `preflight.py:34` imports `whole_kind` and `suite_command`.
- By hand: `census`, `census --write-list`, `prune`.

## Measured findings

- **Each declaration file parsed twice in one check, wasteful, fixed.** `check` called `refusals`, which ran
  `wholes` (and so `json.load`) on every file, then rebuilt the `held` set by running `wholes` on every file again.
  Counted by wrapping `_load` during `check(REPO, "origin/main")`: 1,202 parses of 601 files before, 601 after.
  The `wholes` result is now computed once and shared; `refusals` takes that list. No cache or retained state.
- **A third git call that the second already answers, wasteful, fixed.** After `base_list` ran `git show
  <base>:<list>`, `_base_has_list` ran `git cat-file -e <base>:<list>`, which asks the same question. `base_list`
  now returns None when the base has no list, and `_base_has_list` is deleted. Counted by wrapping `_git`: 3 calls
  (`rev-parse`, `show`, `cat-file`) before, 2 after.
- Wall time of `check(REPO)` on this clone, seven warm runs each: median 0.520 s (min 0.349 s) before, median
  0.172 s (min 0.157 s) after. The figures are from a macOS clone; the door host was not measured.

Equal output: the old module (from git) and the new module gave identical `(lines, rc)` for bases `origin/main`,
`HEAD~200`, and an identical `COULD NOT LOOK` for an unresolvable base (601 files read, 0 refused, the same
20-entry prune NOTE where it applies).

## Tests

New case `t_the_check_reads_each_file_once` in `src/RimMandrake/rimflow/selftest_tests_name_their_part.py`:
on the old code it failed both parts (8 parses of 4 fixture files; git calls `rev-parse`, `show`, `cat-file`);
on the new code it passes (4 parses; 2 git calls). The planted faults `list_by_check` and `growth_unread` were
moved to the new signatures (`refusals(found, listed)`, `base_list` returning None); all three mutants are still
caught. Before and after: `python3 src/RimMandrake/rimflow/selftest_tests_name_their_part.py` 0 cases failed
(before: 0 failed without the new case). Also green after: `src/RimMandrake/Utils/selftest_shared_lists.py`,
`src/RimMandrake/rimflow/selftest_preflight.py`, `src/RimMandrake/Utils/selftest_publish_tree_checks.py`.

## Listed, not fixed

- **Two readings of a row's entries, duplicate-decider, listed.** `refuse_rows` (lines 364-383) decides the entries
  of a row by its own code, apart from `declarations`. The two differ on a test-table row that holds `inputs`:
  `refuse_rows` reads the field and `declarations` does not. The one caller (`shared_lists.py`) passes only
  pipeline rows, where the readings agree, so no record shows divergent answers. Making one call the other changes
  what a check reads, so it is not a small fix.
- **Census parses each file twice, polish.** `census` calls `declarations` and then `wholes` (which parses again);
  `census_lines` also reads every ledger shard whole. `census` runs only by hand.
- `prune` reads the list twice (`current_list` in `main` and in `write_list`): by hand, polish.

## Other categories and unknowns

Dead code: after the deletion of `_base_has_list`, every function has a call site (search over `src`, `.claude`,
the page and the selftest). No unbounded growth: the guard appends to nothing; `whole_unit_list.json` only shrinks.
No stale requirement found. The edit hook's per-edit cost and the door host's wall time: NOT MEASURED. The `prune`
NOTE (20 stale list entries on origin/main) is a reading of the live list, not a code finding; pruning was not run.
