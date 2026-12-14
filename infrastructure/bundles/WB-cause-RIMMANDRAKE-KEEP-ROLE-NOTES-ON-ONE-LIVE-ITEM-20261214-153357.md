# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261214-153357 (cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM)

Unit: rm-detached-bench-rimmandrake-fix-tip-check-red-daf43402-1797262454, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_FIX_TIP_CHECK_RED_DAF43402 | REAL (tool fault) | closed tool-fault at 803465baaa, guard d96d8851b3 | 803465baaa (checker taught, waiver removed), 111656009c (fresh-reader repair) | proof_restore_check.py repo scan new=0 at 111656009c; the tip check's green reading is ops_watch's to note |

Group 1 (one cause): src/RimMandrake/Utils/range_live.py:472 (the load-tick hold of guard_load_tick) rang the tip check red
five times on 2026-12-14. The restore was real: an `except BaseException` handler calls end_hold(), which sends
`jawa/mod_settings_field` action=revert. src/RimMandrake/Utils/proof_restore_check.py read a restore only in a finally,
and did not count a revert as a settings write. 4b6818c16a waived the line. 803465baaa teaches the check both forms
(a catch-all handler that writes back; a revert, direct or through a function of the file that sends one) and removes
the waiver. `except Exception` and a handler that writes nothing back stay hits.

Context after group 1: about 80000 tokens (GO ON).
Evidence: D:\ClaudeWork\scratch\tipred_daf_red.log (red), D:\ClaudeWork\scratch\tipred_daf_final.log (green),
D:\ClaudeWork\rimmandrake\fulltext\d267d388129799ba3197.txt (guard red tail),
D:\ClaudeWork\scratch\rimmandrake\fresh_reads\803465baaa45c96da388cd6ff0e682141822602b (sealed fresh read).
Not covered: a restore reached through two levels of helpers (a function that calls a function that reverts) is not followed.
