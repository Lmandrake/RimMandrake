# FlowWorks 0.2.0 — in-game visit 5 (run three, BENCH detached, ArchSmall)

Skeleton written before the first live call, 2026-12-11 11:15 PST.

## What ran
- 38 rows came from the SteveDesktop test lane before this run (visit-feed jobs). The pipeline reader (`maturation.py next`) asks for 24 checks on the current build (C# changed at d731e5c328: Building_LiquidTank, RM_TankGaugeMath, RM_ExcavationWalls, RM_SubMeshOrderMath, RM_SubmergeDraw).
- Re-queued to the SteveDesktop lane at 11:09 PST (visit 5): J20261211T190947Z-72a306 (12 flowworks-tier scenes), J20261211T191000Z-994d1c (sc_tar_sheet_fire), J20261211T191014Z-897531 (sc_lake_endless), J20261211T191028Z-a77247 (LCB_LIT_CHEMFUEL_BLAST_THROWS).
- Owed by this run on ArchSmall: sc_dig_and_read, sc_fill_tiers, sc_pit_reads, sc_covered_pit, sc_ladder_weight, sc_tank_port_first_hose, WATER_ONE_SURFACE_LIVE (tier flowworks_list); PIT_LOOK_1114_LIVE, OL_OWNER_LOOK_READS (tier evening_20261113); the labelled walk save.

## Progress
- 11:07 PST: ArchSmall bridge taken (BENCH); swapped to tier flowworks_list (22 mods); game-repair: nothing to deploy (copy matches the repo); identity mod_hash 84e02f21 = the d731e5c328 rows.
- 11:14-11:20 PST: extension_proof (calm site save, CLEAN): sc_dig_and_read PASS 4/4, sc_fill_tiers PASS 4/4, sc_pit_reads PASS 7/7; sc_covered_pit run 1 spoiled (the hostile died on the spikes; the scene cannot read a corpse's wounds, a known 2-in-44 outcome) -> UNMEASURED APPARATUS FAULT; run 2 PASS 2/2 (3 new Stab).
- 11:20-11:25 PST: sc_ladder_weight run 1 refused at arm (OVERLAY_NOT_CLEAN: the chains' settings on the same process), sc_tank_port_first_hose run 1 SUCCESS but its receipt's git diff hit a WSL service timeout (COULD NOT LOOK); fresh process: both SUCCESS.
- 11:25-11:27 PST: WATER_ONE_SURFACE_LIVE run 1 on the wrong map (walk save not loaded first) -> APPARATUS FAULT; fresh process with FLOWWORKS_OWNER_REVIEW_VISIT13_SMALL_20261125_0957 loaded: PASS 4/4.

- 11:33-11:40 PST: walk save rebuilt on ArchSmall (walk_stage.py --rebuild): FLOWWORKS_0.2.0_WALK_REBUILT_20261211_113310, 97 signs, walk_twins ok; 98 captures looked at on contact sheets (nothing strange: the dark hole by station 54 is a vanilla steam geyser of the calm site; the rock-rimmed shapes west of station 87 are limestone/steel rock walls).
- 11:45-11:50 PST, tier evening_20261113 (SWBestiary and UtinniPatches deployed from the repo): PIT_LOOK_1114_LIVE PASS 19/19 on SITTING_20261114_PIT_FIXES (loaded past its two dropped mods, as visits 1 and 2); OL_OWNER_LOOK_READS PASS 1629/1629 on the big-pit series staged on the calm site. A first big-pit staging on the SITTING map overlapped a 5 m pit of that save (BP1 depth_fill FAIL at the staging read-back, before any OL read): kept as evidence/bigpit_sitting_map_site_fault, not a row.
- 11:52-12:00 PST: the lane's 15 re-runs: 14 PASS; sc_tar_sheet_fire (kind B, budget 3) run 1 lane COULD NOT LOOK, run 2 ArchSmall spoiled (lit square burned out by tick 1750), run 3 ArchSmall PASS. Measured why the spoil rate is higher than the tag says: the tar sheet spreads sideways by design (500 dL spills stood at 70-225 dL on the strip and both neighbour rows), so the lit end square thins (modledger trap trap:sc-tar-sheet-fire-lit-square-thins-by-spread).
- 12:04-13:20 PST: fresh judge beside the game on the walk (the d731e5c328 repair of look LOOK-FlowWorks-live_game-1-805b2d had never had its fresh judge: that loop stopped on a bridge ReplyLost): LOOK-FlowWorks-live_game-1-9deb51 REFUSED pipe_follows_pit_floor_and_wall (station 91 pipe drawn straight across the pit). The loop's fixer landed bcb05a6abd (C#: the pipe follows the pit floor and walls; selftest_flowworks_pipe_pit_draw.py red on 9680487331, green on the fix); the loop stopped again on jawa/running_mods ReplyLost.
- 13:20 PST: pipeline defect fixed in the sitting: the third judge loop today stopped as real_stop when its own fixer restarted the game. c62f6d746a: LiveEvidence.call makes one more call on a new connection after a lost reply; scene_world.RealBridge re-reads the token on reopen. Test first: selftest_live_evidence_reconnect.py 3 FAIL on the parent, 3 PASS on the fix.
- 13:21-13:40 PST: bcb05a6abd re-opened 36 checks (rerun_relation): 32 re-queued to the SteveDesktop lane (J20261211T212149Z-1f2d50, -212157Z-c2789c, -212208Z-dfd185, -212220Z-e29331, -212227Z-0b2af8, -212237Z-3bcee6: 32 PASS); 4 re-run on ArchSmall after game-repair (WATER_ONE_SURFACE_LIVE, sc_ladder_weight, sc_tank_port_first_hose, sc_tar_sheet_fire: all SUCCESS). Walk re-staged: FLOWWORKS_0.2.0_WALK_REBUILT_20261211_134023 (97 signs, walk_twins ok).
- 13:50 PST: the next look refused on mod-built (build_state.md older than bb7ff9f8df, another run's proof-reader fix); this run, which did not write it, read the change into the bar's row (b44d0494c9; mod_built BUILT).
- 14:07 PST: fresh judge LOOK-FlowWorks-live_game-1-6c70e0 on b44d0494c9: no refusal (verdict COULD NOT LOOK: 29 clauses cannot be read from paused stills, each decided by its in-game check; passed water_reaches_shut_sluice_face and hidden_body_shows_still_sign). pipe_follows_pit_floor_and_wall reads could-not-look there, decided by sc_pipe_down_pit_wall (PASS on the lane on the fixed build).

## What failed and what was done
- No MOD FAIL row this visit. Non-PASS rows (each followed by a PASS on the same build): sc_covered_pit run 1 (APPARATUS FAULT: the hostile died on the spikes; the scene cannot read a corpse's wounds; a known 2-in-44 outcome), sc_ladder_weight run 1 (APPARATUS FAULT: OVERLAY_NOT_CLEAN after the chains on the same process), sc_tank_port_first_hose run 1 (COULD NOT LOOK: WSL service timeout in the receipt), WATER_ONE_SURFACE_LIVE run 1 (APPARATUS FAULT: run on the wrong map), sc_tar_sheet_fire (lane COULD NOT LOOK; ArchSmall run 2 APPARATUS FAULT: spoiled opportunity by designed spread).
- Mod change in the sitting: bcb05a6abd by the judge loop's fixer (a run beside this one, not this run); its fresh read is the loop's next judge, LOOK-6c70e0 (no refusal). No mod fix by this run, so no fix_reviews.jsonl line is owed by this run's own fix.
- No check removed, no item filed: every finding was fixed in the sitting (pipeline: c62f6d746a; record: b44d0494c9).
- For the walk brief (Stage 7): walk_stage.py reports "FlowWorks TEST NOW is stale" (walk_stage.json test_now lines predate 5d712269e1..bcb05a6abd); the Stage 7 brief writes what is tested now.
- Judge polish (blocks nothing): station 01 step edges across one water body (check against sc_one_surface), the Modern N/S span's yellow rail on one side, station 08 shows bare ground at the start tick.

## Owed cases
- Blind challenge cycle 2 lane-1 rows: each NK_* row is decided by the check named in the brief; every one of those checks reads PASS this visit on the current build. NK_RAIDERS_FIND_THEIR_OWN_WAY: raid tests paused, no row.
- Road back (unrun.jsonl): none recorded.
- Raid scene sc_raid_finds_its_way: PAUSED, no row.

## Walk savegame
- D:\ClaudeWork\rimmandrake\instances\b\Saves\FLOWWORKS_0.2.0_WALK_REBUILT_20261211_134023.rws on ArchSmall, staged on the small list (flowworks_list, 22 mods) on a fresh process at the bcb05a6abd build; walk_twins ok (97 signs, 0 aftermath); look labels recorded (design/concepts/FlowWorks/look_cells/FLOWWORKS_0.2.0_WALK_STAGED.json). Captures: D:\ClaudeWork\rimmandrake\showings\walk_stage_FlowWorks_20261211_133923.

## Exit
```
ingame_rows: {sc_dig_and_read: pass, sc_fill_tiers: pass, sc_source_draws: pass, sc_source_refills: pass, sc_lake_endless: pass, sc_pawn_height: pass, sc_pit_reads: pass, sc_covered_pit: pass, sc_hose_look: pass, sc_one_network: pass, sc_trench_cover_pawns: pass, sc_pit_crowd: pass, sc_moat_walkers: pass, sc_islands_walker: pass, sc_walk_reload: pass, sc_walk_switch: pass, sc_walk_second_order: pass, sc_sprinkler_pump: pass, sc_faucet_drink: pass, OL_OWNER_LOOK_READS: pass, sc_geyser_tub: pass, PIT_LOOK_1114_LIVE: pass, WATER_ONE_SURFACE_LIVE: pass, LCB_LIT_CHEMFUEL_BLAST_THROWS: pass, sc_ladder_weight: pass, sc_tank_port_first_hose: pass, LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE: pass, sc_tar_sheet_fire: pass, sc_pipe_down_pit_wall: pass, sc_pool_intake_lift: pass, sc_pump_station_gain: pass, sc_two_liquids_one_network: pass, sc_network_panel: pass, sc_tank_gauges: pass, sc_fountain_loop: pass, sc_fountain_liquids: pass, sc_canal_film_crops: pass, sc_pour_spreads: pass, sc_swale_soaks: pass, sc_rain_fills_moat: pass, sc_dig_controls: pass, sc_pit_depth_look: pass, sc_wet_sluice_face: pass, sc_hidden_body_sign: pass, sc_drawbridge_shores: pass, sc_steel_span_pawn: pass, sc_works_rebuild_turn: pass}
strange_open: 0
savegame: D:\ClaudeWork\rimmandrake\instances\b\Saves\FLOWWORKS_0.2.0_WALK_REBUILT_20261211_134023.rws
exit_met: true
```

## The program's reading of this record (Archmagi, 14:13 PST, `maturation.py next FlowWorks` at 1a05e0d9e7)
- exit tests passing: order, version, hold, road_back_items, exit_met, build_match, unrun_run
- refused only steward_confirms (none in the request): the Conductor's act.
- in-game visit 5: exit met: 62 of 62 in-game checks PASS on checked sites; strange things all explained or filed; savegame D:\ClaudeWork\rimmandrake\instances\b\Saves\FLOWWORKS_0.2.0_WALK_REBUILT_20261211_134023.rws; PAUSED: sc_raid_finds_its_way; open bars: raiders_find_their_own_way.
- Fresh read of the pipeline fix c62f6d746a: TEST GAP (the retry was not exercised through the real reconnect path), repaired by the reader in b5442b75ba; the read ends there.
- ArchSmall left up on tier flowworks_list with the walk save loaded and paused; bridge released.
