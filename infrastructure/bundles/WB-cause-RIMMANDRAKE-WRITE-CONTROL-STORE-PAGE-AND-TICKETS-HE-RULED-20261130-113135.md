# WB-cause-RIMMANDRAKE-WRITE-CONTROL-STORE-PAGE-AND-TICKETS-HE-RULED-20261130-113135

State: working. 6 members. Order: restore, digest, live-read guard, form-lint keeps commit, calibration file out of git,
split shared lists (last: it moves pipeline_tests.json, which the others edit).

- `RIMMANDRAKE_RESTORE_STORE_FROM_ACTS_FILE_BEFORE_ANY_MOVE`: REAL. Ported the reverted 19836b38c778 onto the settings
  table of 6f35226887bd (import inserts, set/undo update with a check of each before value). Tests
  t_every_act_is_copied_to_git and t_the_store_is_restored_from_the_acts_file seen red (export split the last act at
  U+2028; no restore command, exit 2); green after. Planted faults red: no meta rev, row rev 0, no before check, imports
  skipped, no exists check, no store-path check. Live: live store export (377 acts) restores to rev 377, equal; the live
  store has no settings rows yet. Commit: see the item's close.
- Others: classed REAL, not yet started.

Context after group 1: small.
