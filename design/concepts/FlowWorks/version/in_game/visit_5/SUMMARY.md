# FlowWorks 0.2.0 — in-game visit 5 (run three, BENCH detached, ArchSmall)

Skeleton written before the first live call, 2026-12-11 11:15 PST.

## What ran
- 38 rows came from the SteveDesktop test lane before this run (visit-feed jobs). The pipeline reader (`maturation.py next`) asks for 24 checks on the current build (C# changed at d731e5c328: Building_LiquidTank, RM_TankGaugeMath, RM_ExcavationWalls, RM_SubMeshOrderMath, RM_SubmergeDraw).
- Re-queued to the SteveDesktop lane at 11:09 PST (visit 5): J20261211T190947Z-72a306 (12 flowworks-tier scenes), J20261211T191000Z-994d1c (sc_tar_sheet_fire), J20261211T191014Z-897531 (sc_lake_endless), J20261211T191028Z-a77247 (LCB_LIT_CHEMFUEL_BLAST_THROWS).
- Owed by this run on ArchSmall: sc_dig_and_read, sc_fill_tiers, sc_pit_reads, sc_covered_pit, sc_ladder_weight, sc_tank_port_first_hose, WATER_ONE_SURFACE_LIVE (tier flowworks_list); PIT_LOOK_1114_LIVE, OL_OWNER_LOOK_READS (tier evening_20261113); the labelled walk save.

## Progress
- (in progress)
- 11:07 PST: ArchSmall bridge taken (BENCH); swapped to tier flowworks_list (22 mods); game-repair: nothing to deploy (copy matches the repo); identity mod_hash 84e02f21 = the d731e5c328 rows.
- 11:14-11:20 PST: extension_proof (calm site save, CLEAN): sc_dig_and_read PASS 4/4, sc_fill_tiers PASS 4/4, sc_pit_reads PASS 7/7; sc_covered_pit run 1 spoiled (the hostile died on the spikes; the scene cannot read a corpse's wounds, a known 2-in-44 outcome) -> UNMEASURED APPARATUS FAULT; run 2 PASS 2/2 (3 new Stab).
- 11:20-11:25 PST: sc_ladder_weight run 1 refused at arm (OVERLAY_NOT_CLEAN: the chains' settings on the same process), sc_tank_port_first_hose run 1 SUCCESS but its receipt's git diff hit a WSL service timeout (COULD NOT LOOK); fresh process: both SUCCESS.
- 11:25-11:27 PST: WATER_ONE_SURFACE_LIVE run 1 on the wrong map (walk save not loaded first) -> APPARATUS FAULT; fresh process with FLOWWORKS_OWNER_REVIEW_VISIT13_SMALL_20261125_0957 loaded: PASS 4/4.

## Exit
(not yet written)
