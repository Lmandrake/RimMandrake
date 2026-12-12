# Work bundle WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261212-013302

Cause: RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM. Run: rm-detached-bench-ops-maturation-mod-paused-fyeb-tquy-1797039460 (Archmagi, opus). State after the last group, 2026-12-11 6:30 PM PST.

| member | class | outcome | commit | reading |
|---|---|---|---|---|
| `OPS_MATURATION_MOD_PAUSED_FYEB_TQUY` | REAL (line too low) | open, dated wait to 2026-12-12T16:00Z: Conductor act on Pyrelands' fixer-run cap | ac0b2662439 (fresh-read repair 847c513c3f3) | `selftest_paused_alarm_line.py` red on base (9 FAIL), ALL PASS after; new ring 01:53Z is a real pause: Pyrelands steward_spent, 32 fixer runs, the most is 25 |
| `RIMMANDRAKE_FIX_TIP_CHECK_RED_AC30015E` | ALREADY FIXED | closed | cebf519ddd3 | `selftest_exit_reasons_shown.py` rc=0 |
| `RIMMANDRAKE_FIX_TIP_CHECK_RED_D2EFE258` | ALREADY FIXED | closed | d1c65797836 | `selftest_codex_review_fixes.py` rc=0 |
| `RIMMANDRAKE_FIX_TIP_CHECK_RED_6EA11725` | ALREADY FIXED | closed | db497e0e315 | `selftest_live_read_guard.py` rc=0 |
| `RIMMANDRAKE_FIX_TIP_CHECK_RED_DC9C20F7` | ALREADY FIXED | closed | 8cfe52b5b85 | `selftest_rerun_relation.py` 0 of 250 failed |
| `RIMMANDRAKE_FIX_TIP_CHECK_RED_796D670F` | ALREADY FIXED | closed | 8cfe52b5b85 | `selftest_stage_ceiling_arrival.py` PASS |
| `RIMMANDRAKE_FIX_TIP_CHECK_RED_0DF40763` | ALREADY FIXED | closed | 8cfe52b5b85 | `selftest_stage_ceiling_never_started.py` ALL PASS |
| `RIMMANDRAKE_FIX_TIP_CHECK_RED_568C9EC8` | ALREADY FIXED (ejected) | closed | 28cfe42b816 (the eject revert) | `selftest_live_judge_remediation.py` rc=0; the reland of d2435aac58 belongs to RIMMANDRAKE_BUILD_IGNITION_WALK_STATIONS_FOR_ITS_NINE_NEW_BARS |
| `RIMMANDRAKE_FIX_NIGHTLY_DOOR_CEAA008A1AB5E` | ALREADY FIXED | closed | d30dbf71430 (+ f185bb1a5be, c72c1d67346) | boundary_check, time_budget_lint and selftests green; could_not_look_lint reports only, by tests-earn-their-place part 3 |
| `RIMMANDRAKE_WRITE_FLOWWORKS_WALK_STAGE_FILE_PAUSED_AT_BRIEF` | ALREADY FIXED | closed | 459127a2aca | FlowWorks at Stage 8 (his walk), not paused |

- Cause of the alarm: the line `maturation.paused > 0` rang on pauses the tick clears by itself (median 17 min over 320 pauses, 2026-11-15..12-12). The alarm now counts a mod paused 60 minutes or more (rule `paused_min`), page `design/specs/2026-12-12-paused-alarm-line/boundary.md`.
- Left: the Conductor decides Pyrelands' fixer-run cap; the live read of `paused_min` in `reading.json` once the dispatch clone's pointer passes ac0b2662439.
