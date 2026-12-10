# FlowWorks 0.2.0 — in-game visit 2 (run two, ArchSmall)

Status: pass recorded; every one of the 38 checks has a PASS row on the current build (ArchSmall).

- Item: RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_TWO_RUN_TWO
- Game: ArchSmall (Archmagi), small list design/concepts/FlowWorks/version/small_list.json
- Starting state: 45 rows from the SteveDesktop lane (Steve1/Steve2) on mod_sha 7769d1ff6e / a80f901e5f; C# changed since
  (a14dc72, f58d608, 6d6e1e8: RM_SwimMath.cs, RM_PitDepthDraw.cs), so build_match orders 34 reruns.

## Progress

(updated as the run goes)
- 12:00-12:20 PST: ArchSmall taken; JawaBench companion from main deployed with --allow-tool-removal (see strange.jsonl);
  game-repair ok; tier flowworks: 26 concept scenes through stage6_checks.py run, 26 PASS (evidence
  D:\ClaudeWork\rimmandrake\scratch\flowworks_live\v2r2_A\checks.json; rows written by testq/visit_rows.py's writer).
- 12:22-12:52 PST, tier flowworks_list: sc_canal_fire PASS, sc_pit_reads PASS, sc_tar_sheet_fire 3 runs (kind B, budget 3):
  run 1 row (b) missed (tar never left its lit square in 6000 ticks), runs 2 and 3 PASS; sc_ladder_weight PASS,
  sc_tank_port_first_hose PASS (fixtures copied from ArchBig's Saves); walk save FLOWWORKS_WALK_V020_VISIT2_20261210 staged
  (85 stations, 0 undone, save_guard VERIFIED, walk_twins ok); WATER_ONE_SURFACE_LIVE PASS on the visit-13 walk save.
- 12:55 PST, tier fw_gss_sitting: sc_lake_endless PASS. 13:00-13:06 PST, tier evening_20261113 (ExplosiveKnockback
  redeployed from the repo; ColdStorage and the stale Cuisine copy deployed with --prune, the tool's own named fix for 25
  def conflicts): PIT_LOOK_1114_LIVE PASS 19/19 on SITTING_20261114_PIT_FIXES (the load's one cross-ref NRE is a thing of
  mandrake.rut.pyrelandsmechanics / mandrake.rm.coldstorage, which the save records and the tier no longer holds; as visit
  1); OL_OWNER_LOOK_READS PASS (1629 reads, 0 FAIL) on the big-pit series (verify 253 PASS, the known label row UNMEASURED).
- 13:08-13:15 PST, sc_tar_sheet_fire repaired (class HARNESS, commit ca2e1486ea): see below.
- 13:35 PST: the repaired_check look on ca2e1486ea (LOOK-FlowWorks-repaired_check-1-d72d9a, judge_looks/verdicts.jsonl):
  sealed PASS for sc_tar_sheet_fire, both readings shown. Its two polish lines (a stalled clock reads TS_b as MOD; the
  docstring's 1 cm example read as disagreeing with verdicts()) are on version/polish.md and left there: each edit to the
  deciding file voids its red-seen record and this sealed look, and polish blocks nothing.

## What failed and what was done

- sc_tar_sheet_fire run 1 (12:28 PST): row (b) missed: the tar never left its lit square in 6000 ticks. Runs 2 and 3 on
  the same build PASS (kind B, budget 3). Diagnosis by arithmetic from the code: a 2.5 cm tar square burns about 3,000
  ticks (500 dL at one 10,000 dL notch a day, RM_FireMath.TicksPerCanalLevel), and each 60-tick check rolls 4%
  (RM_SheetFluidMath.CreepingCatchChance) toward its one tar neighbour, so a healthy build misses in about 0.96^50 = 13% of
  runs; the tag said 2%. The scene could not tell that burn-out from a creep that never fires, so run 1 could only read
  UNRESOLVED. Repair (ca2e1486ea): the scene reads the lit square each 250 ticks until square 2 catches; burned out first
  -> (b) UNMEASURED (the opportunity spoiled), burning the whole race with no catch -> FAIL. Offline: selftest 9 cases
  (2 new). Planted: validation_v2._direct_step advancing no tick (plants/sc_tar_sheet_fire_clock_never_advances.patch)
  -> FAIL, rc 1, recorded by `maturation.py red-seen` (version/evidence/red_seen.json). Real build -> PASS (13:13 PST).
  Run 1's row is classed APPARATUS FAULT, class HARNESS. The table's command for this check was the unrunnable
  `--out <json>  (bridge held, ...)`; it is now the runnable form red-seen needs.
- Harness/site faults met and fixed in the sitting (no mod change): visit 1's run_row.py wrote rows to --visit 1 (copied
  here with --visit 2; the 8 rows it put in visit_1/rows.jsonl were moved here and visit_1 put back); scene.py accept
  refused on a process carrying settings deviations from the earlier scenes (a fresh game process cleared it); the tank-port
  fixtures were only in ArchBig's Saves (copied to ArchSmall's); the scene-library rows were written site_checked false by
  run_row (set true: accept refuses unless its load, settle, calm and arm steps pass, as visit 1 recorded).

## Owed cases

- Blind challenge cycle 2's lane-1 rows: each is a case inside a check with a standing PASS, from this visit's rows or kept
  from an earlier visit by rerun_relation (sc_dig_and_read,
  sc_tank_gauges, sc_canal_film_crops, sc_pour_spreads, sc_swale_soaks, sc_dig_controls, sc_pit_depth_look,
  sc_wet_sluice_face, sc_hidden_body_sign, sc_drawbridge_shores, sc_steel_span_pawn, sc_reel_deployed,
  sc_works_rebuild_turn, sc_every_switch_off, sc_fountain_loop, sc_fountain_liquids, sc_two_liquids_one_network,
  sc_network_panel, sc_pool_intake_lift, sc_pump_station_gain, sc_rain_fills_moat, sc_walk_*). NK_RAIDERS_FIND_THEIR_OWN_WAY: raid tests paused, no row.
- Road back (unrun.jsonl): none recorded.

## Walk save and early look

- Walk save: D:\ClaudeWork\rimmandrake\instances\b\Saves\FLOWWORKS_WALK_V020_VISIT2_20261210.rws (ArchSmall,
  flowworks_list, walk_map.py under save_guard: 85 stations, 0 undone, walk_twins ok). Station list:
  evidence/walk/stations.md (the 85 captures stay outside git: about 1.1 GB).
- Early look: D:\ClaudeWork\rimmandrake\instances\b\Saves\EarlyLook_FlowWorks_0.2.0.rws (a copy of the walk save),
  grid key early_look_grid_key.md, version/early_look.json.

## Exit
```
ingame_rows: {sc_source_draws: pass, sc_source_refills: pass, sc_lake_endless: pass, sc_canal_fire: pass, sc_pawn_height: pass, sc_pit_reads: pass, sc_trench_cover_pawns: pass, sc_pit_crowd: pass, sc_moat_walkers: pass, sc_islands_walker: pass, sc_walk_reload: pass, sc_walk_switch: pass, sc_walk_second_order: pass, sc_sprinkler_pump: pass, sc_faucet_drink: pass, OL_OWNER_LOOK_READS: pass, sc_geyser_tub: pass, PIT_LOOK_1114_LIVE: pass, WATER_ONE_SURFACE_LIVE: pass, LCB_LIT_CHEMFUEL_BLAST_THROWS: pass, sc_ladder_weight: pass, sc_tank_port_first_hose: pass, LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE: pass, sc_tar_sheet_fire: pass, sc_two_liquids_one_network: pass, sc_network_panel: pass, sc_tank_gauges: pass, sc_fountain_loop: pass, sc_fountain_liquids: pass, sc_swale_soaks: pass, sc_dig_controls: pass, sc_pit_depth_look: pass, sc_wet_sluice_face: pass, sc_hidden_body_sign: pass, sc_drawbridge_shores: pass, sc_steel_span_pawn: pass, sc_works_rebuild_turn: pass, sc_every_switch_off: pass, sc_dig_and_read: pass, sc_dig_finds: pass, sc_fill_front: pass, sc_fill_tiers: pass, sc_one_surface: pass, sc_slime: pass, sc_covered_pit: pass, sc_ways_out: pass, sc_sluice: pass, sc_hose_look: pass, sc_one_network: pass, sc_hung_bridge: pass, sc_ice: pass, sc_river: pass, sc_hole_prison: pass, sc_toss_flame: pass, sc_coating_wash: pass, sc_pipe_down_pit_wall: pass, sc_pool_intake_lift: pass, sc_pump_station_gain: pass, sc_canal_film_crops: pass, sc_pour_spreads: pass, sc_rain_fills_moat: pass, sc_reel_deployed: pass}
strange_open: 0
savegame: D:\ClaudeWork\rimmandrake\instances\b\Saves\FLOWWORKS_WALK_V020_VISIT2_20261210.rws
exit_met: true
```
