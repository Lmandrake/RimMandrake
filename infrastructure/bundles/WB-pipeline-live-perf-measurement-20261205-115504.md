# WB-pipeline-live-perf-measurement-20261205-115504

System: pipeline:live-perf-measurement. Worker: detached BENCH run, 2026-12-05.

| member | class | outcome | ledger |
|---|---|---|---|
| RIMMANDRAKE_SPREAD_SHADE_GRID_RECOMPUTE_OVER_ITS_INTERVAL | REFUSED (DirectSun game work under the DirectSun pipe stop, act ct_000303; no readiness list) | rehomed to mod:DirectSun, `REFUSED BY BUNDLE:` note with the fix design, claim released | home 0b52913bc7, note b4ab0a7d2e, release e3baba2da8 |
| RIMMANDRAKE_CUT_CHOKING_SPORES_TICK_COST_ON_ROT_MAPS | REFUSED (TheRot game work; TheRot is not on mod_pipeline.advancing) | rehomed to mod:TheRot, `REFUSED BY BUNDLE:` note with the design question | home e2f13b808c, note 994c09a008 |

Evidence: both tickets had no home of their own and inherited pipeline:live-perf-measurement from the parent
investigation RIMMANDRAKE_ISOLATE_GAME_FREEZES_SMALLEST_LIST_BEYOND_ONE_MOD, so the Workshop dispatcher read them as
pipeline work. After the rehome, list_dispatch.held_work reads the DirectSun stop and list_dispatch._off reads DirectSun
OFF and TheRot NOT ADVANCING (probe run 2026-12-05, on this clone's ledger). Lesson filed:
infrastructure/state/lessons/20261205T120600Z-BENCH-child-ticket-inherits-pipeline-home.md.
No code, def or art changed; no polish owed; no fresh reader owed; no live pass (nothing built).

State: all members have an outcome. Bundle done.
