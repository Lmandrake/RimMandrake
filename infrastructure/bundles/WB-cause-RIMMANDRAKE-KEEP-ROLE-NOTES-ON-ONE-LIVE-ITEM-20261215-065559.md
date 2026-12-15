# Work bundle WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261215-065559

Unit: the tip check reds that hold the runner pointer (alarm RUNNER_RUNS_OLD_CODE). Clone: /home/mandrake/rm/runs/clones/OPS_RUNNER_OLD_CODE_CHASE_VGBJ.det. Seat BENCH.

## Classes (read against origin/main 2eeb098f61, 2026-12-15 07:00Z)

| item | class | evidence | outcome |
|---|---|---|---|
| OPS_RUNNER_OLD_CODE_CHASE_VGBJ | REAL | tip check of 06:50Z held pointer 3c48de81387b on new reds selftest_conductor_cards.py (green now) and selftest_work_starters_census.py (5/7: Utils/scene_sitting_run.py:233 launches a game, on no list) | fixed at 7e0760e73d; closed (pointer 6dbb0d000596 at 07:31:51Z; ops_watch cleared 08:05:16Z, lag 0.0) |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_10B5E0A6 | REAL | selftest_scene_conversion.py 18/21: scene._site_reading read the REAL ArchBig site_watch journal for a fake world; a live run's RUN_ACTIVE readings made it COULD NOT LOOK | fixed at 7e0760e73d (scene_fake.FakeWorld sets its own RM_SITE_WATCH_DIR), fresh-read repair f644f61a4d; closed |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_43A4FA2E | ALREADY FIXED | green on 2eeb098f61; fixed 893f04ac34 | closed |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_C3323D5E | ALREADY FIXED | green on 2eeb098f61; fixed 893f04ac34, 9d0b586bc1 | closed |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_9160CCC5 | ALREADY FIXED | green on 2eeb098f61; fixed 9d0b586bc1 | closed |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_C5849F2C | ALREADY FIXED | green on 2eeb098f61; fixed 41d2985d5b | closed |

## Landed

- 7e0760e73d: the fix (scene_fake.py, selftest_scene_conversion.py new check, work_starters.py NOT_STARTERS entry).
- 19c34a7de8: polish (scene_fake load windows one at a time; selftest_scene_library case; polish line removed).
- f644f61a4d: the fresh reader's repair (journal isolation checked on ArchBig and ArchSmall).
- Fresh read: /mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/19c34a7de8d24cced903a302f8d90e37eb056421 (TEST GAP, repaired by the reader).

## Next

- Nothing: every member has its outcome.
