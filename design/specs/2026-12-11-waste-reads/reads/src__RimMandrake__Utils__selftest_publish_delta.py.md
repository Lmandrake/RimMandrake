# Whole waste read: selftest_publish_delta.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 201.
Read all 772 lines (42,391 bytes) at origin/main `47b636339fcd8dc6767a50fd92d91459db9ebaab` on 2026-12-16
(Work Desktop, macOS arm64, 16 cores), between 09:20 and 10:00 PST. The source was unchanged at origin/main
`b040665065a7a55812f6c8ad802f3de0345137f0` when this report was written. Source SHA256:
`536a429a546fac7378ac5d624758130a69a443adcb53148bd2d0b66b6da0be05`. Newest source commit:
`6070ec3d0def8717c1741248148194cd432c1e58`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3766`, dated 2026-12-08
(cleanCount 11). No report in `reads/` and no clean record dated after 2026-12-11 covers this file. The file has no
flag. A detached worker launched for position 201 alone owns it.

## Recurring caller

The queue entry has no timer chain. The file is a door check: the pipeline-test row
`src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_publish_delta.py.json` makes `./publish` run it when a
landing touches its import closure or its `inputs` globs. `boundary_pages.d/2026-12-01-publish-door-delta.boundary.md.json`
names it as the tests file of `design/specs/2026-12-01-publish-door-delta/boundary.md`. The file is therefore on the
landing path. Its import closure measured 806 paths (`publish.door_inputs`). Since 2026-12-01, 44 commits on origin/main
touched its declared `inputs` globs alone (18 of them `publish_tree_checks.json`). A landing that touches `publish.py`,
`door_reads*.py` or `treecheck_slots.py` also selects it.

## Measured findings

- **Promise wrappers run the small-lane tests a second time, wasteful, listed.** Twelve `t_` functions of this file
  (`t_small_publish_passes_held_slots`, `t_independent_trees_never_shared`, `t_door_keeps_a_timing_record`,
  `t_refresh_keeps_records_fresh`, `t_refresh_red_raises_the_door_alarm`, `t_refresh_finishes_a_pass_on_one_tip`,
  `t_refresh_yields_to_a_waiting_tip_check`, `t_refresh_reads_its_oldest_uncovered_landing`,
  `t_refresh_retries_a_lost_fetch_race`, `t_refresh_red_is_not_a_failed_unit`, `t_refresh_runs_under_the_door_bypass`,
  `t_footer_lands_pipeline_code_once`) only call functions of `selftest_publish_small_lane.py`. They make 21 calls.
  At origin/main `b040665065`, all 21 are in that file's own `TESTS` tuple, and its own row runs them.
  `t_refresh_red_opens_the_publish_incident` was added to that tuple between `47b636339f` and `b040665065`.
  Measured on this Mac: these twelve wrappers took
  138.6 s of the 290.5 s run (48%). The import closure of `selftest_publish_small_lane.py` (675 paths) is a strict
  subset of this file's closure (806 paths), so each landing that selects the small-lane row also selects this row.
  On each such landing the 21 tests run twice. The header comment states the reason: the page's tests file must run the
  promise names, and `code_review_status.py` reads one tests file per page. **Not fixed.** The smallest fix (drop the 21
  duplicated calls and make the page's promise names map to the
  small-lane file) changes what the clean-code check and the door read. By the job's rules that is not a small fix.
- **The row's declared seconds is 15 times the measured run, stale record, listed.** The row declares `seconds: 20`.
  The whole run took 290.8 s wall on this Mac (`/usr/bin/time -p`, one run alone). The two largest parts were
  `t_door_keeps_a_timing_record` at 47.2 s and `t_unrelated_existing_red_warns_once` at 36.6 s. The
  test-time-budget fit (`design/specs/2026-12-04-test-time-budgets/boundary.md`) uses recorded medians when it has
  them, and the row's figure is the `_config.json` record ("one run alone on archmagi 2026-11-15"). How much the fit
  leans on the stale 20 when recorded medians exist: NOT READ. **Not fixed:** changing the figure changes what the
  budget check reads. A re-measure on Linux is needed before the row is rewritten.

## Other categories

- **Dead code:** none found. Every planted fault in `mutants()` names a live symbol. Counts of each name in its
  module: `split_pre_existing` 6, `holds_the_door` 3, `takes_wide_slot` 2, `pipeline_scope` 7, `BACKGROUND` 3,
  `PLATFORM` 2 in `publish.py`; `_pass_tip` 2, `tip_waiting` 2, `_coverage` 2, `bounded` 8, `_load_stop` 3 in
  `door_reads_refresh.py`. `selftest_proof_restore_check.py` still exists, and `refusal_paths.json` still names it once.
  `PUBLISH_LEGACY_PIPELINE_SELECTION` is still read by `publish.py` and `door_reads_refresh.py`.
- **Two deciders:** none. The tests call `publish`/`door_reads` and decide nothing themselves.
- **Unbounded growth:** none. Every fixture is inside a `TemporaryDirectory`. `t_a_fixture_red_stays_off_the_alarm_ledger`
  points `RM_OPS_WATCH_DIR` at a temp folder.
- **Retired requirement:** none found. The `memo` in `t_historical_catches_keep_their_check` is a measured repair
  (item `RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED`). Here that test took 14.6 s.

## Tests

The run was on unchanged origin/main `47b636339f`, with no edit, and each test was timed alone:
31 PASS, 1 FAIL, 290.8 s. The red is `t_directory_open_does_not_read_descendants`, at
`assert {"src", "second"} <= DR.parse(fds)["dirs"]`. The directory-open hook records no `dirs` on macOS. It is
pre-existing, and the position 162 report (`src__RimMandrake__Utils__door_reads_refresh.py.md`) records the same red.
`main()` stops at the first red, so a plain run on the Mac never reaches the 24 tests that follow it. In this read
they were run one by one, and all 24 passed. No code changed, so there is no after-run.
`--mutants` was not run.

## NOT READ

- The Linux run time of this row at the door, and how often a real landing selects it: COULD NOT LOOK. This Mac has no
  door timing record (`door_timing` store) and no `/home/mandrake/rm`.
- Whether the budget fit uses the row's `seconds: 20` or a recorded median for this row: NOT READ.
- `publish.py`, `door_reads.py`, `door_reads_refresh.py`, `selftest_publish_small_lane.py` and
  `selftest_publish_tree_checks.py` themselves. Each has its own queue entry or owner.
- No daily saving is claimed. The 138.6 s duplicate cost per co-selected landing is a Mac measurement and is not
  extrapolated to the Linux machines.
