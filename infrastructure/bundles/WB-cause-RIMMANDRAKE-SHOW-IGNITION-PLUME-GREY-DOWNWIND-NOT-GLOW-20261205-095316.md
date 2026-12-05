# WB-cause-RIMMANDRAKE-SHOW-IGNITION-PLUME-GREY-DOWNWIND-NOT-GLOW-20261205-095316

System: cause:RIMMANDRAKE_SHOW_IGNITION_PLUME_GREY_DOWNWIND_NOT_GLOW. Worker: detached BENCH run, 2026-12-05.

| member | class | outcome | ledger |
|---|---|---|---|
| RIMMANDRAKE_FIX_HUMANLIKE_LIFESTAGE_READ_RED_ERROR_EVERY_LOAD | REAL, REFUSED (the fix is a FlowWorks build; FlowWorks is OFF by pipe, act ct_000395, and ./tweak refuses a mod off the advancing list) | home mod:FlowWorks; shaped (two path-lacks checks, both red now, plus a Conductor route); `REFUSED BY BUNDLE:` note with the ready two-line fix; dated wait to 2026-12-09 on the Conductor's decision | home fe286b275e, shape 5c8f9b6478, note 7f5fd3ecdc, wait 9013793b3d |

Evidence: design/specs/2026-12-03-rimworld-1-7-first-load/readings.md traces the error to FlowWorks RM_Swim.ProfileOf; RM_PitFillEffects.IsSwimmer
has the same unguarded read. mandrake.rm.biomes hard-requires mandrake.rm.flowworks (src/RimMandrake/EnvironmentalHazards/About/About.xml),
so every walk with Biomes loads FlowWorks. No code, def or art changed; no polish owed; no fresh reader owed; no live pass (nothing built).

State: all members have an outcome. Bundle done.
