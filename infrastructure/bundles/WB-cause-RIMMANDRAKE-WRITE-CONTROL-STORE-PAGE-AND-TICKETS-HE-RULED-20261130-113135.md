# WB-cause-RIMMANDRAKE-WRITE-CONTROL-STORE-PAGE-AND-TICKETS-HE-RULED-20261130-113135

State: working. 6 members. Order: restore, digest, live-read guard, form-lint keeps commit, calibration file out of git,
split shared lists (last: it moves pipeline_tests.json, which the others edit).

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
- Next: calibration file out of git, split shared lists.

Context after group 4: about 380k.
