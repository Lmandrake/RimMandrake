# WB-cause-RIMMANDRAKE-FIX-WALK-RAID-SIX-FAILED-ROWS-AFTER-CRASHES-20261203-121844

System: cause:RIMMANDRAKE_FIX_WALK_RAID_SIX_FAILED_ROWS_AFTER_CRASHES. Worker: detached BENCH run, 2026-12-03.

| member | class | outcome | ledger / commits |
|---|---|---|---|
| RIMMANDRAKE_ISOLATE_GAME_FREEZES_SMALLEST_LIST_BEYOND_ONE_MOD | REAL (live investigation) | cause named and the largest one fixed; two smaller causes filed | fix 7354b4c9b4, reader repairs 9472b55a71, flags 71fd71b521 |

What the sitting found (ArchBig, 21-mod FlowWorks list, fresh RM_TheRot quicktests):
- The freezes are tick work of our mods, not the engine. The always-on TPS record (2,711 running windows, 7 days, both
  games) shows 10- and 11-mod lists with 0 of 36 windows over 50 ms, and 96% of the freeze windows are one slow tick.
- Largest: RM_MapComponent_AcceleratedRot swept the whole map in one tick of 250: 185-475 ms (vanilla Filth.ThinFilth,
  ~0.5 ms a call, clearing map-gen filth). Fixed: a strided sweep (RM_RotSweepKernel); live 5.9-14.5 ms.
- Filed: RIMMANDRAKE_SPREAD_SHADE_GRID_RECOMPUTE_OVER_ITS_INTERVAL (ShadeGrid recompute every 2000 ticks, 76-82 ms;
  Direct Sun is pipe off) and RIMMANDRAKE_CUT_CHOKING_SPORES_TICK_COST_ON_ROT_MAPS (1.62 ms a tick steady; a TheRot design call).
- Named, not filed: colonist ticks of 20-28 ms (vanilla job search on a 35k-thing map; the Explosive Knockback sitting
  measured the same, mod on and off). Under the 50 ms line alone.
- Ruled out: GC as the main cause (32 of 637 freezes), vsync (the Direct3D line is another window appearing).
- New instrument: jawa/thing_tick_timing (per-ThingDef Thing.DoTick timing), proof prove_thing_tick_timing.py.

Open for the Conductor: the EnvironmentalHazards fix is code in the biomes composite, which is not on the advancing list
of the game-work pause (owner, 2026-12-02). It keeps behaviour (the same rot per thing a period) and removes the freeze
that every live perf reading on an RM_TheRot map carried. Undo: `git revert 9472b55a71 7354b4c9b4` (the EH paths only).

State: all members have an outcome. Bundle done.
