# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261213-215246 (cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM)

Unit: rm-detached-bench-rimmandrake-fix-tip-check-red-cc638b64-1797198780, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_FIX_TIP_CHECK_RED_CC638B64 | REAL | closed | 7dd2ef7b66 | the tip check reruns selftest_job_title.py at the next origin/main tip (ops_watch); offline GREEN at 7dd2ef7b66 |

Group 1: `chronicle/tools/rate_records.py` `call_sonnet` started `claude -p` with no `--name` (since 9c1b923357), so
`src/RimMandrake/rimflow/selftest_job_title.py` read `chronicle/tools/rate_records.py:102 UNTITLED argv` (red, rc=1, on 53018d061d).
The start now adds `JT.title_args("Chronicle record rating", "Sonnet reader of record <rid>")`. After: selftest_job_title GREEN 0 failed,
chronicle/tools/selftest_draw_and_rate.py OK, selftest_effort_ladder GREEN, Utils/selftest_launch_permissions GREEN.
Fresh reader: `fresh_reader.py read --fix 7dd2ef7b66` answered "No paths need a fresh read."

Context after group 1: 98108 tokens (GO ON).
Evidence: /mnt/d/ClaudeWork/rimmandrake/scratch_jt_red.log, scratch_jt_green.log, scratch_publish_cc638.log, scratch_fresh_cc638.log.
