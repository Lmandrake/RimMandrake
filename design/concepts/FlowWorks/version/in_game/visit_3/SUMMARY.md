# FlowWorks 0.2.0, in-game visit 3 (Stage 6)

Driver: RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_THREE_RUN_THREE (detached, BENCH seat), game Steve2 (SteveDesktop), started 2026-12-10 7:38 PM PST.

## Progress
- 7:45 PM: 35 rows already in rows.jsonl from the test lane on Steve2 (34 PASS, sc_canal_film_crops FAIL UNRESOLVED, unclassed). Owed with no row: WATER_ONE_SURFACE_LIVE, sc_ladder_weight, sc_tank_port_first_hose, sc_tar_sheet_fire. Bridge of Steve2 taken.
- 7:48 PM: sc_canal_film_crops rerun on Steve2: 11/11 PASS, 0 errors, BUT on a 28-mod list an earlier lane job left loaded (not the flowworks tier): that row is APPARATUS FAULT / UNMEASURED and decides nothing. The 19:05 lane row (only FILM_no_new_error_line failed, on one vanilla Anomaly "Research book had no valid projects" error; FlowWorks makes no books) is classed ENVIRONMENT FAULT.
- 7:56 PM: the four flowworks_list checks need three workshop mods absent on SteveDesktop: copied into Steve2's own Mods (VE Chemfuel 2792917473, More Ritual Seats 3411913071, Dubs Bad Hygiene Lite 2570319432) with the fixtures and walk saves from ArchSmall's Saves. All four games then held by other runs (ArchBig Pyrelands, ArchSmall UtilityCreatures, Steve1 quiet maps, Steve2 a Pyrelands lane job).
- 8:14 PM: lane jobs queued for this visit: sc_canal_film_crops (J20261211T040345Z-f4679a, tier flowworks) and sc_tar_sheet_fire (J20261211T041350Z-a39de5, tier flowworks_list; the three workshop mods copied into Steve1's Mods too, so the tier resolves on either Steve game). WATER_ONE_SURFACE_LIVE, sc_ladder_weight and sc_tank_port_first_hose have no lane route (stage6_checks.py place: no program reads their verdict): driven by this run on the first free game; the walk save needs ArchSmall or ArchBig.
- 8:21 PM to 8:26 PM: Steve2 free; swapped to tier flowworks_list (22 mods, tier_load.py check: TRUE) and ran sc_ladder_weight PASS, sc_tank_port_first_hose PASS, sc_tar_sheet_fire PASS, WATER_ONE_SURFACE_LIVE PASS. Lane jobs J20261211T040345Z-f4679a and J20261211T041350Z-a39de5 cancelled (this run ran both checks itself).
- 8:30 PM: walk save FLOWWORKS_WALK_V020_VISIT3_20261210 staged, but it carried jawaBenchTuned/jawaBenchSaveDirty True and an 'OVERLAY settings' stamp on every capture: sc_tar_sheet_fire's settings set had tainted the process. Deleted on Steve2 and ArchSmall; Steve2 restarted; WATER_ONE_SURFACE_LIVE rerun on the fresh process (PASS, 8:43 PM); walk restaged as FLOWWORKS_WALK_V020_VISIT3_CLEAN_20261210 (no marks). Guard added so this cannot pass again: walk_twins.py refuses a tuned walk save (d2b5208125, test red 27/34 before, 34/34 after; the fresh reader repaired it further in 69f6c5ab64: marks read only under <game>, a truncated save is could-not-look).
- 8:47 PM: sc_canal_film_crops on tier flowworks (13 mods, fresh process) failed only FILM_no_new_error_line again: a vanilla OrbitalTraderArrival fired during the advance and Book.GenerateBook logged 'Research book had no valid projects' (no FlowWorks frame). Class SITE: the calm site load resets the storyteller. Scene repaired (e5f13d90bc: storyteller held off for the scene's advance only, restored on exit); planted fault film_off (plants/sc_canal_film_crops_film_off.patch) read FAIL rc 1, the real build PASS rc 0 (8:54 PM); red-seen recorded; repaired_check look LOOK-FlowWorks-repaired_check-1-809aa8 sealed PASS. The 19:05 lane row and the 20:47 row are classed APPARATUS FAULT / SITE; the 19:48 row (28-mod list a lane job left) is APPARATUS FAULT, not on the tier.
- 8:59 PM: Steve2 bridge released.
- 9:19 PM: maturation.py next refused sc_ladder_weight and sc_tank_port_first_hose: the scene verdict ledger read ZERO, because the Steve2 receipts carried no map kind (the fixtures' made stage files, scratch/scene_stages/made/*.json, were not copied to SteveDesktop with the saves). APPARATUS FAULT of this run's copy, not the mod. Stage files copied; both scenes rerun on ArchSmall (free; swapped to tier flowworks_list, exact; fresh process) at 9:27 PM: both SUCCESS, receipts map_kind colony, untainted, RELEASE. ArchSmall left on flowworks_list.
- 9:31 PM: maturation.py next on Archmagi (where the walk build is read): those two ArchSmall rows did not count, because ArchSmall's identity could not tie its HugeThings, Ignition and CrackedLands to source. Ran `maturation.py game-repair FlowWorks --game ArchSmall --kind visit` (small list deployed, companion rebuilt, game restarted: 38/38 list builds current), then reran both scenes at 9:35 PM: SUCCESS both. Those are the counted rows.

## Failures and what was done
- sc_canal_film_crops: SITE (storyteller incident during the scene). Repaired e5f13d90bc, planted FAIL and real PASS shown, look PASS. No mod fault.
- Walk save tuned: harness/process fault, not a mod fault. Restaged clean; guard d2b5208125 + 69f6c5ab64.
- No MOD-class failure; no mod fix made in this sitting; no check removed; no item filed.

## Owed cases
- WATER_ONE_SURFACE_LIVE: PASS on a fresh untuned process (8:43 PM, evidence/WATER_ONE_SURFACE_LIVE_20261210T204308.log).
- sc_ladder_weight and sc_tank_port_first_hose: PASS on Steve2 (8:21, 8:22 PM) but counted for no bar (no map kind); PASS again on ArchSmall at 9:27 PM (receipts with map kind, but ArchSmall's small list not tied to source) and at 9:35 PM after game-repair: the 9:35 PM rows count. sc_tar_sheet_fire: PASS (8:24 PM, Steve2). All on tier flowworks_list.
- sc_canal_film_crops: PASS after the SITE repair (8:54 PM), shown both ways.
- Raid scenes stay paused (raid_pause); none is among the 39.

## Setup notes
- Three workshop mods copied from Archmagi into Steve2's and Steve1's Mods so tier flowworks_list resolves on SteveDesktop: VE Chemfuel 2792917473, More Ritual Seats 3411913071, Dubs Bad Hygiene Lite 2570319432. Fixtures copied into Steve2's Saves: FLOWWORKS_LADDER_WEIGHT_FIXTURE, FLOWWORKS_TANK_PORT_FIXTURE(+_PLANT_SECOND_HOSE_UNCOUPLED), FLOWWORKS_WALK_V020_VISIT2_20261210, FLOWWORKS_OWNER_REVIEW_VISIT13_SMALL_20261125_0957.
- Game build on every row: 1.7.5028 rev893.

## Walk savegame
- D:\ClaudeWork\rimmandrake\instances\b\Saves\FLOWWORKS_WALK_V020_VISIT3_CLEAN_20261210.rws on ArchSmall (Archmagi), byte-identical copy on Steve2 (sha256 6b055687370decbe1bf934a046ccc79d56d5d8641f1b3601916d8033df294230). Staged on the mod's small list on a fresh process: 85 station signs, 7 notes, walk_twins.py check ok (0 aftermath stations), save_guard VERIFIED, no jawaBenchTuned/SaveDirty marks. Look labels recorded (look_cells/FLOWWORKS_WALK_V020_VISIT3_CLEAN_20261210.json).
- Captures (86, about 3.5 MB each, so not copied here): /mnt/d/ClaudeWork/rimmandrake/scratch/flowworks_live/v3r3/walk2; contact sheets in /mnt/d/ClaudeWork/rimmandrake/scratch/flowworks_live/v3r3/sheets2. Strange things: strange.jsonl (2, both explained).

## Exit
```
ingame_rows: {LCB_LIT_CHEMFUEL_BLAST_THROWS: pass, LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE: pass, sc_dig_controls: pass, sc_drawbridge_shores: pass, sc_faucet_drink: pass, sc_fountain_liquids: pass, sc_fountain_loop: pass, sc_hidden_body_sign: pass, sc_hose_look: pass, sc_islands_walker: pass, sc_moat_walkers: pass, sc_network_panel: pass, sc_one_network: pass, sc_pipe_down_pit_wall: pass, sc_pit_crowd: pass, sc_pit_depth_look: pass, sc_reel_deployed: pass, sc_source_draws: pass, sc_source_refills: pass, sc_sprinkler_pump: pass, sc_steel_span_pawn: pass, sc_swale_soaks: pass, sc_tank_gauges: pass, sc_trench_cover_pawns: pass, sc_two_liquids_one_network: pass, sc_walk_reload: pass, sc_walk_second_order: pass, sc_walk_switch: pass, sc_wet_sluice_face: pass, sc_works_rebuild_turn: pass, sc_lake_endless: pass, sc_canal_film_crops: pass, sc_pool_intake_lift: pass, sc_pour_spreads: pass, sc_pump_station_gain: pass, sc_ladder_weight: pass, sc_tank_port_first_hose: pass, sc_tar_sheet_fire: pass, WATER_ONE_SURFACE_LIVE: pass}
strange_open: 0
savegame: D:\ClaudeWork\rimmandrake\instances\b\Saves\FLOWWORKS_WALK_V020_VISIT3_CLEAN_20261210.rws
exit_met: true
```
