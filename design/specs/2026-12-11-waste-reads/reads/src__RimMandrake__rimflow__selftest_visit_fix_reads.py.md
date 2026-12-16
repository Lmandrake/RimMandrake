# Whole waste read: selftest_visit_fix_reads.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 229.
Read all 359 lines (20,971 bytes) at origin/main `35a0c122d360bc363c77c3fbcbb66cb5ba7dec8b` on
2026-12-16, by detached worker w9 on the Work Desktop. Source SHA256:
`8785c7eba05f26bd8b269f000f7cd1fd6e70a3957ebf8abb4192ba7347556198`.

## Before the read

`git pull --rebase` succeeded; the clone was clean. The older record is the flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:619` (2026-12-10). No `reads/` report and no clean
`code_review` record dated after 2026-12-11 covers this file: the report for `visit_fix_reads.py` only ran this
selftest. The historical flag stays debt; this read neither clears it nor declares the file CLEAN.
The source's newest commit was `743b4112d4` (waste read 108 added `test_no_owed_job_reads_no_ledger`).

## Recurring caller

`queue.json` records no timer chain for this file. The one recurring caller is the landing:
`./publish` runs it through `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_visit_fix_reads.py.json`
(declared budget 15 s) when one of its eleven declared inputs changes. `run_selftests.py --only` runs it by hand.
No other file imports it.

## Measurements

- Whole run: 7 suites, 20 test methods, `Ran 7 tests in 1.422s`, wall 1.89 s (`/usr/bin/time -p`), rc 0.
  This is 13% of the declared 15 s budget.
- Per method: `test_recorded_utility_exit_and_tag` 1.496 s, `test_recorded_utility_visit_offers_reads` 0.309 s,
  `test_stale_census_holds_tag_after_sound_read` 0.131 s, `test_router_replay_live_look_before_build_and_review`
  0.112 s; the other 16 methods total 0.28 s.
- Profile of the slowest method (0.736 s under cProfile): 12 git subprocesses (0.45 s) from `mod_built.read` and
  `visit_fix_reads.changed_paths`, and one ledger-shard replay in `maturation.ledger_items_caused` (0.13 s,
  109,482 events). This is the work that the method exists to exercise: it replays the recorded
  UtilityCreatures visit 1 against the real repo and its `mod/UtilityCreatures/v0.1.0` tag. Removing it would
  change what the check reads; it is not a waste fix.
- Temporary state: the fixture folder comes from `selftest_wrong_check_fixed_in_sitting.TMP`
  (`selftest_own_dirs.own_dir_for_run`); after the run, 0 `selftest_wrong_check_*` folders were left in the
  temporary directory, and `git status` stayed clean (no live store written).

## Findings

- **Wasteful work on the landing path: none significant.** 1.9 s per landing run, dominated by the replay of real
  recorded state that the test is there to read.
- **Growth with no bound: none.** The test reads the frozen `rows.jsonl` of UtilityCreatures visit 1 and the
  ledger shards; the shard replay grows with the ledger, but that cost belongs to `maturation.py` (read whole in
  the 2026-12-12 standard scan), not to this file.
- **Dead code, polish.** Three unused names: `import json`, `import tempfile`, and `SimpleNamespace` imported in
  `test_recording_returns_while_filing_waits`. `patch.object(V, 'published_job', ..., create=True)` keeps
  `create=True` although `visit_fix_reads.published_job` exists (line 67); harmless. Not fixed: polish on an
  unchanged file.
- **Two deciders of one fact: none.**
- **A requirement that is gone: none found.** Every test method is wired into one of the seven `t_*` wrappers
  that `main()` runs; each wrapper name matches a promise of `design/specs/2026-12-10-visit-fix-reads/boundary.md`.

## Tests before and after

No code changed. `python3 src/RimMandrake/rimflow/selftest_visit_fix_reads.py`: 7 of 7 OK, rc 0.

## NOT READ

The run time on SteveDesktop or a Linux seat clone, where `./publish` usually runs: COULD NOT LOOK from this
Mac; the Mac reading is 1.89 s. The ledger's daily growth, which sets the slowest method's replay cost: NOT READ.
The correctness of the boundary page's promises (the older flag's subject) was not re-judged.
