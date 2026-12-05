# Work bundle WB-item-RIMMANDRAKE-MAKE-IGNITION-SMOKE-DRIFT-AND-SIGN-THE-SKY-PALL-20261205-194508

State after group 1 (the one member), 2026-12-05 12:15 PM PST.

| member | class | outcome |
|---|---|---|
| RIMMANDRAKE_MAKE_IGNITION_SMOKE_DRIFT_AND_SIGN_THE_SKY_PALL | REAL (three parts) | work landed by another BENCH run (0a42cea857d) while this bundle built its own version; this bundle fixed the station text (a2d4a83d51c) and re-shaped the checks; live look owed, dated wait to 2026-12-06 |

- This bundle's own version (billow field in RM_SmokePaint, a 'smoke pall' condition, suites smoke_motion and pall_sign,
  a game_smoke `motion` check, a repaired `hover_wisp` check) is not landed: origin/main had the other run's design of the
  same fix. It is kept on the helper clone's branch
  `backup/RIMMANDRAKE_MAKE_IGNITION_SMOKE_DRIFT_AND_SIGN_THE_SKY_PALL.det-pre-sync-20261205_120557-4199388` (commit 4199388129e).
- Offline on the landed tree (a2d4a83d51c): selftest_ignition.py 11/11 PASS; smoke_flow 7/7; sky 14/14.
- Owed live: the flow sheets move in game (TransparentPostLight must honour mainTextureOffset), and RM_SmokySky shows in the
  condition list under a thick pall. The Conductor was told (message 2026-12-05 12:13 PM PST).
