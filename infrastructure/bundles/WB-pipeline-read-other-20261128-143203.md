# Work bundle WB-pipeline-read-other-20261128-143203 (pipeline:read-other)

State, 2026-11-28. Worker seat BENCH, detached clone RIMMANDRAKE_READ_FIX_0C32EB4ECE_WITH_FRESH_EYES.det.

## Plan

One group: the fresh reads of 9 files for 5 reader tickets. The worker read the launch-raised page, the
selftest_detached_helper.py test of its promise and selftest_sync_test_mods.py. Three read-only Opus readers (rm-builder,
told not to read the fix diffs) read the FlowWorks files. The worker fixes each Problem test first, then marks each file
clean (or flags it) and closes each ticket whose `fresh_reader.py holds` check holds.

## Done

- 0C32EB4ECE: boundary.md and selftest_detached_helper.py: nothing significant (selftest 0 failures). CLEAN. Closed at 8011124dfc.
- 8CEF3064FC: selftest_sync_test_mods.py: nothing significant (ALL PASS). CLEAN. Closed at 8011124dfc.
- 75A4C57AAE: raid_trench_proof.py and selftest_raid_trench.py: nothing significant (selftest ok). CLEAN. Three nits on FlowWorks polish.md.
- BDECE401B4: the DLL matches its .srchash (dll_source_stamp.py check MATCH). DLL and .srchash CLEAN.
  RelativeRulesChecks.cs: case PitPrison_food_reaches_the_centre_of_a_drained_pit ran in no deciding row (bar
  drained_hole_is_a_prison: "fed and kept like any prisoner"). Fixed at 2ca2190624: T_PRISON's `--only` gains PitPrison*.
  red-seen: green under a planted fault (RM_PitPrisonCare.cs:137 far lip -> touch lip) before the edit, red after; the
  real build is green with 24 cases. Polish d2090986a3 (the row's observes text). RelativeRulesChecks.cs FLAGGED.
  Fall_deep_drops_can_kill_by_metres is in no row either, but fall death is in no 0.1.0 bar: a polish line with risk:.
- 28C2B903F1: selftest_extensions.py: its sanity line "a planted unclaimed bar did not come back uncovered" was false
  while real bars are uncovered (measured: 4 today). The fix reads the probe against the real uncovered list. The
  four-bar and two-toggle drift that keeps the suite red is FlowWorks polish.md line "2026-11-26 ... selftest_extensions.py
  is red on main". That line stays, because claiming the bars needs new north-star chains.

## Next

- Nothing. All 5 tickets are closed: 0C32EB4ECE and 8CEF3064FC at 8011124dfc, 75A4C57AAE at 894a3e4066, BDECE401B4 at
  2ca2190624, 28C2B903F1 at 773ebdec09 (selftest_extensions.py FLAGGED). The bundle end files the fresh reader of the
  two fixes (test_table.json T_PRISON row, selftest_extensions.py). No live pass: both fixes are offline test wiring.
