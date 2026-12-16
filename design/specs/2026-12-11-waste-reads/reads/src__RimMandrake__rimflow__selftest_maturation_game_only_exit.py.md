# Whole waste read: selftest_maturation_game_only_exit.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 258.
Read all 237 lines (13,316 bytes) at origin/main `064b799a3e92a60f985c789570316656f385d4b0` on
2026-12-16, 10:35–10:50 PST, on the Work Desktop (macOS). Source SHA256:
`fa3385b60903ccba969bdb95c0e3d1238afe06d8e5685e415788053646c131c7`; newest source commit `600ffef587`.
The file is unchanged at origin/main `cb710fad5199a8b450680d5250159857d676e221` (checked before landing).

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3340`, 2026-12-06,
before the rule date, so the read is owed. No reads/ report covered the file. The file is not flagged. The
queue entry has an empty timer chain.

## Callers

- No timer, service or hook runs the file. The queue's static timer chain is empty, and a search of `src/`,
  `infrastructure/` and `.claude/` for the name found only its two pipeline_tests.d records, the acceptance
  script, ledger and review records, and its boundary page.
- **Landing.** `./publish` runs it as a pipeline test
  (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_maturation_game_only_exit.py.json`,
  recorded `"seconds": 0.3`), when a change touches the file or what it reads. This is the path where waste counts.
- **Acceptance.** `src/RimMandrake/rimflow/acceptance/game_only_exit_guards_break_accept.py` runs it as a
  subprocess against broken copies of `maturation.py`. That script is run by hand, not on a loop.
- **Imports.** No module imports it.

## Measurements

One run under `/usr/bin/time -l`: 1.66 s wall, 0.20 s user, 0.32 s sys, 34.6 MB max RSS. 31 of 31 checks
passed, rc 0. Five more runs: 1.08–3.45 s wall, 0.19–0.21 s user, all PASS. The wall spread comes from
parallel waste workers on the same Mac, because user time stayed flat. Per test, in process, with subprocess
starts counted over `Popen.__init__`:

| test | s | subprocess starts |
|---|---|---|
| import of `maturation` | 0.47 | 0 |
| `t_game_only_exit_skips_owed_judge_and_named_rows` | 0.06 | 2 |
| `t_unfixed_problem_still_refuses` | 0.12 | 2 |
| `t_offline_row_without_named_item_still_refuses` | 0.29 | 8 |
| `t_not_game_only_move_unchanged` | 0.28 | 12 |
| `t_owed_judge_from_other_cause_still_refuses` | 0.23 | 6 |
| `t_evaluate_gives_bars_only_when_game_only_passes` | 2.01 first run, 0.31 under cProfile | 12 |

All 44 subprocess starts in a full run are `git`: 2 for each `read_exit` on a temp root (from
`maturation.blind_facts`), `conductor_assert.commit_now` (2 for each `evaluate`), and 3 `git rev-parse
--git-path` on the clone. They are the reads of the real code under test.

## Findings

- **Wasteful work in this file: none significant.** Each test builds one small temp root (about 12 files)
  and makes one to five real `read_exit` or `evaluate` calls. Each call is one case that the boundary page
  names, and no two calls read the same case. The git starts belong to `maturation.blind_facts` and
  `conductor_assert.commit_now`, outside this read, and cost about 0.23 s of 12 calls in the slowest test.
- **Growth with no bound: none.** The file writes only under its `mkdtemp` folder `TMP` (`mat_goexit_*`),
  and `main()` removes it. Measured: 0 `mat_goexit_*` folders in `$TMPDIR` before and after a run.
  `main()` removes `TMP` after the loop, not in `finally`, but each test's exception is caught, so only a
  `KeyboardInterrupt` or a crash of the interpreter leaves the folder.
- **Dead code: none.** Each helper (`check`, `put`, `lines`, `make`, `read`) and constant (`MOD`, `TT`,
  `BOTH`, `FAILS`) occurs two or more times (per-name word count: 30, 14, 7, 14, 12; 15, 2, 5, 4). All 6
  `t_` functions are in `main()`'s list, and all `make()` keywords are used by a caller.
- **Two deciders of one fact: none in this file.** `main()` wraps `M.conductor_decides` to read as a launched
  run, and `t_not_game_only_move_unchanged` wraps it again per case and restores it in `finally`. The two
  wraps decide different cases, and both call the real function.
- **A requirement that is gone: none.** The Conductor-decision cases match the owner ruling the comment cites
  (2026-12-06, `RIMMANDRAKE_ENACT_CONDUCTOR_ADVANCES_PAST_GATES_LATER_PHASE_NEVER_HOLDS`), and every promise
  case passes on the current `maturation.py`.
- **Polish (a record, not waste): the recorded `"seconds": 0.3` in the pipeline_tests.d test record is under
  every Mac run here (1.08–3.45 s wall).** `publish.py` uses recorded seconds to defer a nightly check that
  cannot fit the time left (`publish.py:3420`, `3534`), so a low figure lets the check start late. The
  figure was likely measured on another machine. It is not changed here, because the Mac runs were under
  load from parallel workers and no run on the machine that runs `./publish` was taken.

## Tests

`python3 src/RimMandrake/rimflow/selftest_maturation_game_only_exit.py` on unchanged origin/main: 31 of 31
PASS, rc 0, on 6 runs. No code changed, so there is no after run.

## NOT READ

- The run on Archmagi or SteveDesktop, where `./publish` usually runs it, and its timing there against the
  0.3 s record: COULD NOT LOOK from this Mac.
- `maturation.py` (`read_exit`, `evaluate`, `exit_met_clause`, `bars_named_by`, `blind_facts`),
  `conductor_assert.py` and `judge_certificate.py` were read only as far as the profile needed. Their own
  waste is not judged here.
- The acceptance script `game_only_exit_guards_break_accept.py` was not run.
