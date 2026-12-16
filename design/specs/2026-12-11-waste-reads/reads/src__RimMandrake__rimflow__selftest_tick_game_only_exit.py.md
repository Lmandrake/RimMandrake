# Whole waste read: selftest_tick_game_only_exit.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 215.
Read all 505 lines (28,934 bytes) at origin/main `1848a7e8f8b25af3d3c811498aa205ff1e9e45db` on
2026-12-16, 10:07–10:25 PST, on the Work Desktop (macOS). Source SHA256:
`4a193f5cb0e95b66671a018dd10fb08b396bcd4118723106a88f72262c39d5ca`; newest source commit `744b280783`.
The file is unchanged at origin/main `39053d15710d05121cfdfcb36a6ff9de2aec55d2` (checked before landing).

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:4156`, 2026-12-10,
before the rule date, so the read is owed. No reads/ report covered the file. The 2026-12-03 flag was
cleared by `infrastructure/state/code_review/flags/BENCH.jsonl` (unflag, 2026-12-05). The queue entry
has an empty timer chain.

## Callers

- No timer, service or hook runs the file. The queue's static timer chain is empty, and a search of
  `src/` and `infrastructure/` for the name found only its two pipeline_tests.d records, its boundary
  page record and two importers.
- **Landing.** `./publish` runs it as a pipeline test (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_tick_game_only_exit.py.json`,
  budget `"seconds": 11`), when a change touches the page or the file. This is the path where waste counts.
- **Imports.** `selftest_stage_act_lands_on_its_base.py:20` imports the module for `_root()`. The import
  makes the module-level `mkdtemp` folder and reads `L.config()` (one control-store read), and nothing else.

## Measurements

The run took 11.48 s wall time, 5.23 s user, 1.95 s sys, 360 MB max RSS (`/usr/bin/time -l`, one run).
17 of 17 tests passed, and they passed again on 6 more runs. Per-test wall time, in-process, one run:

| test | s | subprocess starts |
|---|---|---|
| `t_act_advances_and_lands` | 5.53 (4.81 under cProfile) | 3 |
| `t_a_spent_live_set_at_stage6_goes_with_the_visit_to_a_free_game` | 8.70 under cProfile | 52 |
| `t_pilot_holder_waits_for_the_version_problem_fixer` | 1.37 (4.52 under cProfile) | 0 |
| `t_a_file_git_ignores_is_never_landed` | 0.73 | 3 |
| `t_unlanded_act_puts_files_back`, `t_refused_act_raises_and_writes_nothing` | 0.43, 0.34 | — |
| the other 11 | ≤ 0.02 each | — |

Where the time goes (cProfile, subprocess counts patched over `Popen.__init__`):

- `t_act_advances_and_lands`: 4.5 of 4.8 s is `maturation.advance` → `refusal_contract.submit` →
  `free_status`. `free_status` runs `run_check`, which starts `python3 selftest_maturation.py --submit`
  (3.5 s), and `brief_hash`, which reads the rule bytes (`brief_text._rule_bytes`, 0.97 s, 88 file opens).
  The cost is in `refusal_contract.py`, a calibration cache that is empty in each fresh temp state dir.
  This file makes one call to the act, and the act is the subject of the test.
- Stage-6 test: 52 subprocess starts over 5 ticks. Each tick starts `scene_empty_game.py` twice (10
  in all), and starts `git fetch`, `merge-base`, `log -p`, `rev-parse --absolute-git-dir` and
  `rev-parse --git-path` once (5 each), plus 12 `git show` for the in-game fixture copy. These are the real
  tick's own per-tick reads (`MD.tick`), and the test runs the real tick on purpose (its docstring says so).

## Findings

- **Wasteful work in this file: none significant.** Each slow test pays for the real code it tests: one
  game-only act, or five real ticks that drive five states the boundary page names. Each tick is one state
  (launch, live, pause, expanded set, both held), so no tick repeats another. The per-tick git and
  `scene_empty_game.py` starts are costs of `maturation_dispatch.tick`, outside this read. The
  `free_status` run of `selftest_maturation.py --submit` on an empty cache in each fresh state dir costs
  3.5 s of the 11 s. **Listed** for the reader of `refusal_contract.py`. Seeding that cache in this file
  would change what the act's check reads, so it is not a small fix.
- **Growth with no bound: none.** The file writes only under its `mkdtemp` folder `TMP`, and `main()`
  removes the folder in `finally`. The control store that `L.config()` makes at import
  (`control.py:247`, `rm-control-selftest-*`) is removed at exit by `_cleanup_test_db`. Traced: the
  folder `rm-control-selftest-feogk684` was made at line 31 and was gone after exit. The other new
  `rm-control-selftest-*` folders that appeared during this read came from parallel workers' processes.
  An importer that calls no `main()` leaves `TMP` behind (`selftest_stage_act_lands_on_its_base.py`).
  That cost belongs to the importer, and the importer was not read here.
- **Dead code: none.** Each helper (`road_back`, `It`, `_root`, `_snap`, `_bridge`, `_spent_rows`, `_fx`,
  `_s`) and constant has a caller in the file. The search was a per-name word count, and every name occurs
  more than once. All 17 `t_` functions are in `main()`'s list.
- **Two deciders of one fact: none in this file.**
- **A requirement that is gone: none.** The fixer-brief text pins (`"Run no live test in this run"`,
  2026-12-03) match the current rule as the test's comment states it.
- **Polish (fixture gap, not waste): the Stage-6 test's `world["games"]` map names `stevedesktop` and
  `stevedesktop.b` but not `stevedesktop.c` (Steve3).** The live `maturation_dispatch.json` gained
  `stevedesktop.c` on 2026-12-13 (`bc66796320`). The test passes only because `settings_source.py` gives a
  test process the frozen fixture `rimflow/fixtures/settings/rimflow/maturation_dispatch.json`, whose
  `host_games` still lists two games. A test process is one whose argv[0] is `selftest*`, among other
  marks. Measured: under `python3 -c` with argv `['x']`, the same test raised `KeyError: 'stevedesktop.c'`
  at the stand-in bridge lambda (line 404). `./publish` and `run_selftests.py` run it as a test process,
  so the landing path is unaffected. Adding `stevedesktop.c` to the stand-in `world` would make the test
  pass on either settings file. It is not made here, because no landing path fails today.

## Tests

`python3 src/RimMandrake/rimflow/selftest_tick_game_only_exit.py` on unchanged origin/main: 17 of 17 PASS,
rc 0, on 7 runs. No code changed, so there is no after run.

## NOT READ

- The run on Archmagi or SteveDesktop, where `./publish` usually runs it, and its timing there against the
  11 s budget: COULD NOT LOOK from this Mac. The 11.48 s here is one Mac run.
- `refusal_contract.py`, `maturation_dispatch.tick`, `scene_empty_game.py` and the importer
  `selftest_stage_act_lands_on_its_base.py` were read only as far as the profile needed. Their own waste
  is not judged here.
- Memory: 360 MB max RSS was read once. What holds it was not measured.
