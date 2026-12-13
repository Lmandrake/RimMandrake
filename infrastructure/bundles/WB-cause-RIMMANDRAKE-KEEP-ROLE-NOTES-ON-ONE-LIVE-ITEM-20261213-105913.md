# Work bundle WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261213-105913

Seat: BENCH. Members: 1. State after group 1: every member has an outcome.

| member | outcome | commit | reading |
|---|---|---|---|
| OPS_INGAME_VISIT_DRIVE_DPOF | closed (tool-fault) | ae68450c69 | selftest_ingame_visit_owed: 2 FAIL on base (guard 2d1c41b044), PASS after (103 ok with the reader repair abd1bb0961); live probe of the fixed collector on Archmagi's real reading: MEASURED 0 queued (ExplosiveKnockback, GimmeSomeSlack), base reads waiting |

Cause: INGAME_VISIT_NO_DRIVER rang on 2026-12-13 three times for capacity waits. Two of the rings were bridge_held rows with ArchBig, ArchSmall, Steve1 and Steve2 all held by live runs (ExplosiveKnockback visit 2, LeaningScrub visit 1).
The third ring was GimmeSomeSlack visit 3, whose steward Gemini whole job sat in codex_lane state queued, booked as whole-job:<item> and probed in systemd as not found.
The fix: decide_ingame writes games_full when every game it tried is taken, and the tick row writes whole_queued (queued_whole_jobs). ops_watch.ingame_visit_owed reads both as 0 queued; the no-progress clock still counts them.
Fresh read (Codex): TEST GAP x2 (a mixed queued and active unit; t_both_unavailable accepted driver_busy), repaired at abd1bb0961, PASS after.
Live state at close: the fix runs on Archmagi only when the verified pointer (7a16bc04f12b, held by tip red RIMMANDRAKE_FIX_TIP_CHECK_RED_398D6F96) passes ae68450c69. Until then the series reads the old code's 'waiting'.
