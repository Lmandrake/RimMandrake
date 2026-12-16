# Whole waste read: game_only_exit_guards_break_accept.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 341.
Light pass (owner card 2026-12-16: finish at lower cost). Read all 87 lines at origin/main
`15d043e7bbb6b89bfb531fc1851d77793adc14d0` on 2026-12-16, on the Work Desktop.
Source SHA256: `9a460f84db9986b8929635d1127ffba4664afd1f4582a5142efe6aeaf0e506f5`.

## Before the read

The file exists. Newest commit `2284813f87` (2026-12-02). Newest clean records:
`infrastructure/state/code_review/BENCH.jsonl` (2026-11-28, sha256 differs, pre-dates this content) and
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` (2026-12-06, sha256
`9a460f84...6f5` — matches the source now). Both predate 2026-12-11, so a fresh read was owed.

No recurring caller: checked `git grep -rn "game_only_exit_guards_break_accept"` across
`src/RimMandrake/Utils/systemd`, `infrastructure/*/`, `.claude/settings.json`, and
`pipeline_tests.d/tests/*.json` (where a glob names the script as its `"test"` field, which would mean
the publish door runs it). No hit in any of those: the script is listed only as a `pipeline_files` entry
(an *input* that triggers other tests when it changes, not a caller of it), in `boundary.md`/`polish.md`
design prose, in a closed ledger `verify` event (item `RIMMANDRAKE_UNBLOCK_GAME_ONLY_ADVANCE_AT_BLIND_EXIT`,
closed 2026-11-20), and in a one-shot 2026-12-05 outside-reviewer scan log entry. It is a hand/CI-run
acceptance script, not a loop, timer, hook, or publish-door test.

## Findings

- **Dead code: none.** All six imports (`os`, `shutil`, `subprocess`, `sys`, `tempfile`, plus
  `boundary_check as B`) and all module constants (`REPO`, `SRC`, `PAGE`, `TEST`, `FAULTS`) are read.
  `run()` and `main()` are both called. No unused parameter or symbol found by grep.
- **Everything else: not read at this pass's depth** (light pass; polish only, no fix needed since no
  dead code was found).

## Tests

`python3 src/RimMandrake/rimflow/acceptance/game_only_exit_guards_break_accept.py` run once (no code
changed, so no before/after pair needed): `PASS 7/7` (unplanted copy green + all 6 planted faults caught),
~12 s wall.

## NOT READ

Full waste-and-rot categories beyond dead code (wasteful work, unbounded growth, duplicate deciders) —
light pass scope only. Whether the `300.0`s timeout in `time_budgets.json` is tight against the ~12 s
measured run: not assessed.
