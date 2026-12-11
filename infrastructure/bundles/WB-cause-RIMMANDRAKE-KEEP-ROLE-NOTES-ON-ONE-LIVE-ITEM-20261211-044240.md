# Work bundle WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261211-044240

Cause: RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM. Run: rm-detached-bench-ops-ingame-visit-drive-dpof-1796964283 (Archmagi, opus). State after the last group, 2026-12-10 9:30 PM PST.

| member | class | outcome | commit | reading |
|---|---|---|---|---|
| `OPS_INGAME_VISIT_DRIVE_DPOF` | REAL (tool fault) | closed, ring class tool-fault | a9264631f0bf (fresh-read repair 372016d2b19) | `selftest_ingame_visit_owed.py` red on the base (2 FAIL), PASS after; the collector reads MEASURED 0 `busy` on the Archmagi dispatch reading |
| `RIMMANDRAKE_FIX_TIP_CHECK_RED_06AFF897` | ALREADY FIXED | open, dated wait to 2026-12-11T11:00Z; the ticket lane closes it on the tip check's cleared note | 47f286a216c (another run) | `selftest_boundary_check.py` rc=0 on 372016d2b19 |

- Cause of the alarm: the FlowWorks visit 3 driver ran on SteveDesktop, and `ops_watch.ingame_visit_owed` probed only the systemd of Archmagi. `far_run` now counts such a driver.
- Incident: the first draft of `t_remote_driver_is_busy` deleted the real run record of the live FlowWorks driver. The record was restored from the SteveDesktop host record at 8:59 PM PST. The test now sets `RM_DISPATCHER_STATE` to its temp folder. A lesson is filed.
- Nothing is left for this bundle.
