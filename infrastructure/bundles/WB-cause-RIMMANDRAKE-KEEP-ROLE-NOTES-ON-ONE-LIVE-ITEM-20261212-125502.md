# Work bundle WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261212-125502

Seat: BENCH. Members: 1. State after group 1: every member has an outcome.

| member | outcome | commit | reading |
|---|---|---|---|
| OPS_INGAME_VISIT_DRIVE_DPOF | closed (tool-fault) | 55822f4f7357 | selftest_ingame_visit_owed t_far_whole_job_is_busy FAIL 2 on base, PASS after; outcome check on Archmagi rc=0 at 2026-12-12T13:19:53Z (MEASURED 0 queued) |

Cause: GimmeSomeSlack visit 2 rang INGAME_VISIT_NO_DRIVER at 36 min on 2026-12-12T12:40Z.
Its driver was the Codex whole job rm-codex-job-a919193d9bf146b797e1cf65a7e4e583, which ran on SteveDesktop.
ops_watch.ingame_visit_owed probed Archmagi's systemd for that unit, read it not found, and called the visit undriven.
The fix: maturation_dispatch.far_live writes the row's far_live (live whole jobs on another host), and ops_watch counts them as drivers.
Fresh read (Codex): TEST GAP on the alarm thresholds, repaired at 7e43369fa2; selftest PASS (96 ok) after.
