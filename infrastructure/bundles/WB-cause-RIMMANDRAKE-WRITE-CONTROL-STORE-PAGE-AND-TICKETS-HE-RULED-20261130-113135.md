# WB-cause-RIMMANDRAKE-WRITE-CONTROL-STORE-PAGE-AND-TICKETS-HE-RULED-20261130-113135

State: working; restart from here (groups 1 to 5 done; the calibration member is the last). 6 members. Order: restore, digest, live-read guard, form-lint keeps commit,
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

## Next, in order

1. `RIMMANDRAKE_STOP_COMMITTING_GENERATED_JUDGE_CALIBRATION_FILE` (claimed by restart 1 at 32c81c4da1c, no code yet).
   The pipeline list is now pipeline_tests.d/: edit its rows with shared_lists.py, not the old file.
   Measured 2026-11-30 07:53 PST at load 13: both free checks take about 1 s (`evidence_gate.py corpus check` 0 s,
   `selftest_maturation.py --submit` 1 s, both rc 0), so status() may run a free check on a cache miss.
   Callers of RC.status at run time: guiding_prose.py:442, coverage_judge.py:1791 and :2225, set_down_judge.py:249
   (all model_check families today; maturation and evidence_gate read their rows through maturation.py).
   `git grep -l 'judge_calibration|load_calibration|RM_JUDGE_CALIBRATION|calibrate('` names about 60 files: most
   tests point RM_JUDGE_CALIBRATION at a temp single file, which the plan keeps. Measured: of 179 commits to
   infrastructure/state/judge_calibration.json in 14 days, maturation_advance changed in 132 and evidence_gate in 104:
   the two free_check families, whose rows a program rebuilds at no cost. The other 10 families are model_check: their
   status, hash, last_run, was and reset_at are records of paid model runs that no generator rebuilds (skill
   frozen-artifacts: never regenerate those away). Design (delegated: a choice between known fixes):
   - the single file leaves git; `infrastructure/state/judge_calibration/<family>.json`, one per family, holds the
     definition (brief, planted, cases, free_check or model_check, timeout_s, tolerate, pass_mark, abstain, note) and,
     for a model_check family only, its paid record;
   - a free_check family has no recorded status in git: refusal_contract.status() runs its free check where it is read,
     cached under the agent storage root by brief hash;
   - load_calibration() reads the folder, and still a single file that a test names with RM_JUDGE_CALIBRATION;
     calibrate() writes one family file;
   - selftest_calibration_rows_current.py reads status() (the generator), not a committed row;
   - readers to move: refusal_contract.py (CALIBRATION_REL, calibration_path, load_calibration, status, calibrate),
     acceptance/advance_calibration_bound_accept.py, acceptance/calibration_registry_door_accept.py, the
     pipeline_tests.json inputs and pipeline_files row, publish.FORM_CHECKS (selftest_calibration_rows_current.py may
     leave it), maturation.py comments, docs. About 15 tests use RM_JUDGE_CALIBRATION or load_calibration: run them.

Context after group 5 (restart 1): saved here, so the next group starts fresh.
