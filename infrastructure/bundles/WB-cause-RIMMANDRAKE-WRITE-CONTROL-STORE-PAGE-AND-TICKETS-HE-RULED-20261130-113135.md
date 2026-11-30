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
- Others: classed REAL, not yet started.

Context after group 2: moderate.
