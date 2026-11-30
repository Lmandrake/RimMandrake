# WB-cause-RIMMANDRAKE-WRITE-CONTROL-STORE-PAGE-AND-TICKETS-HE-RULED-20261130-113135

State: done (restart 2, 2026-11-30): all 6 members closed. 6 members. Order: restore, digest, live-read guard, form-lint keeps commit,
split shared lists (restart 1 took it before the calibration file, on the launcher's word), calibration file out of git.

- `RIMMANDRAKE_RESTORE_STORE_FROM_ACTS_FILE_BEFORE_ANY_MOVE`: REAL. Ported the reverted 19836b38c778 onto the settings
  table of 6f35226887bd (import inserts, set/undo update with a check of each before value). Tests
  t_every_act_is_copied_to_git and t_the_store_is_restored_from_the_acts_file seen red (export split the last act at
  U+2028; no restore command, exit 2); green after. Planted faults red: no meta rev, row rev 0, no before check, imports
  skipped, no exists check, no store-path check. Live: live store export (377 acts) restores to rev 377, equal; the live
  store has no settings rows yet. Published 8a60af155ea1; closed.
- `RIMMANDRAKE_SEND_STORE_ACTS_TO_DAILY_DIGEST_WITH_UNDO`: REAL. Took delegated_digest.py from the orphan Codex patch
  (bundle 20261130T103517Z), reshaped to the Conductor's call of 2:33 AM PST: the token-blind page shows only the count
  and the owner folder; each act (setting, before, after, who, ./pipe undo) goes to
  D:\ClaudeWork\rimmandrake\ops_watch\owner\store_acts_<date>.md. Codex's blind.py undo-on-page and control.py
  act_details not taken. Fixed a Codex fault the test found: a run that did not read the store froze store_floor at
  None (the whole backlog would list). Test red first (no store_act_read); planted faults red (no undo, lines on page,
  no store floor). selftest_blind_contract BASE gained store_act. Live dry run: 8 acts since today's digest.
  Published 552d79ed50d1; closed.
- `RIMMANDRAKE_GUARD_LIVE_READS_IN_TESTS_FAIL_AT_AUTHOR`: REAL. test_process.refuse_live_read under RM_DOOR_NO_LIVE_READS
  (set by publish.door_env); machine_line.loadavg is the one load reader (4 direct os.getloadavg sites moved);
  account_live.read and RimBridge.connect on live ports ask it. Page design/specs/2026-11-30-door-live-read-guard/.
  selftest_live_read_guard.py red first (6 of 6), green after. All 332 door checks run under the flag: 327 green, 5 red,
  all five the guard's (selftest_account_end, _account_plan, _list_dispatch, _list_shape, _pilot_stage_runs); each now
  brings a quiet load. Fault found and fixed test first: the guard took a stub set before import as live (now compares
  with posix.getloadavg).
  Published 8b77f4dd98a2 (245 door checks green under the flag); closed.
- `RIMMANDRAKE_KEEP_COMMIT_ON_FORM_LINT_REPAIR_MECHANICAL_ONES`: REAL. publish.py: Refuse carries its red checks;
  FORM_CHECKS (the census's form lints, boundary_check, the two stale-file checks, the polish door) keep the commit on
  HEAD with the repair named; MECHANICAL (stale or missing mod-ledger views) is rebuilt, committed as a form repair,
  checked once more on a new landing tree, and lands. Page design/specs/2026-11-30-form-fault-keeps-commit/.
  selftest_publish_form_lint_keeps_commit.py red first (5 of 6), 6 of 6 after; selftest_publish.py green.
  Live: the publish of 941528ad945 met a real could_not_look_lint red and kept the commit. The polish door left out of
  FORM_CHECKS: selftest_polish_door holds its undo, and the census does not class it. Published a8fb58b625c1; closed.
- Blind review filed: new_machinery_review.py file 8a60af155ea 552d79ed50d 8b77f4dd98a 941528ad945 a8fb58b625c.
- `RIMMANDRAKE_SPLIT_SHARED_LISTS_ONE_FILE_PER_ROW`: REAL. `src/RimMandrake/Utils/shared_lists.py` (page
  design/specs/2026-11-30-shared-lists-one-file-per-row/) reads, writes and adds rows: pipeline_tests.d/{_config.json,
  tests/<row>.json, pipeline_files/<row>.json}, boundary_pages.d/{_config.json, <row>.json}; row_name is the key with
  src/RimMandrake/ or design/specs/ off, / as ., Windows-illegal characters as _ plus a sha1 suffix. Migrated 309 test
  rows, 322 globs, 316 pages, each equal to the old lists. Every reader moved (publish.pipeline_cfg, boundary_check,
  could_not_look_lint, failure_counter_lint, time_budget_lint, known_results_rerun, nightly_scope, new_machinery_review,
  store_write_census, land.sh + land_door.py reading the landing tree with git, about 12 selftests and acceptance
  scripts). selftest_shared_lists red first (no module; then a glob whose row file starts with _ read as prose), 8
  tests green, a real git merge of four writers clean and the same row a conflict. Fixed on the way: selftest_nightly_scope's
  door-order regex (red on HEAD since 3da842776ef), control_acts_export_breaks' copy of the live settings (refused by
  the door's guard), probe_result_promise_breaks' copy lacked shared_lists.py. Polish done and removed: code_review_status
  reads off-glob pages, land.sh -z for quoted paths, time_budget_lint keeps stays= after class=, new_machinery_review
  _field, four pipeline rows. Left on polish.md with their reasons: publish.py's three ledger-write lines (one says it
  stays; one is a not-handled guarded by ledger_lint; one a WARNING wording), boundary_check _offline_names (no
  registered selftest reaches it), failure_counter_lint shell counters (a feature), seat_dirt.py (another file).
  Published 3ec47f815d4..f184ada2099 (196 door tests green), 23d703445cc (lessons), c050347ec07 (new_machinery_review
  counts no list row as machinery: the 949 rows made a 171 kB title the ledger refused). Closed by list_dispatch;
  fresh readers and the blind review filed.
  Still naming pipeline_tests.json in prose: selftest_calibration_rows_current.py:11, selftest_maturation.py:2342,
  selftest_red_dispatch_build_live.py:258: fix them inside the calibration member, which touches those files.

- `RIMMANDRAKE_STOP_COMMITTING_GENERATED_JUDGE_CALIBRATION_FILE`: REAL. The registry is
  infrastructure/state/judge_calibration/, one file per family (page design/specs/2026-11-30-judge-calibration-folder/).
  Model families keep their paid record; maturation_advance and evidence_gate hold their definition only, and
  refusal_contract.status runs their free check, cached under RM_REFUSAL_DIR by the hash of brief, check files and
  judging fields (fork guard RM_CALIBRATION_GENERATING). judge_calibration.json left git; .gitignore names it.
  selftest_calibration_rows_current reads the generator with no cache and left publish.FORM_CHECKS.
  selftest_judge_calibration red first, green after; 5 planted code faults and 3 planted data faults red.
  advance_calibration_bound_accept.py was cut by the 10-min background limit (UNMEASURED); the cheaper test decided
  its claim: the rows test is in the maturation.py door selection, red with no maturation_advance file, green on the
  real folder. Readers moved (two acceptance scripts, four selftests); prose fixed (docstrings, LEXICON, two skills,
  tool_traps' false --help bullet deleted, three lessons merged). Published 55fc2d1bb33, 26637469891 (could_not_look_lint),
  db636cc317d (polish); closed. Blind review RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_2663746989_BLIND filed.
  Polish lines on maturation.py, publish.py, code_review.md and designer.md stay: my edits there are comments or
  prose, and my tests do not cover the code that those lines name.

## Next

Nothing. The bundle's end files the fresh readers (work_bundle.reader_step).
