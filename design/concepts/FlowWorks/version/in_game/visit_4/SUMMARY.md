# FlowWorks 0.2.0 — in-game visit 4 (run two, BENCH detached, Steve1)

Skeleton written before the first live call, 2026-12-11.

## What ran
- 34 of the 38 checks have rows of this visit from the SteveDesktop test lane (RUNNER ingest, Steve1 and Steve2), all PASS SUCCESS on mod_sha 823269cf8f.
- Owed by this run: sc_lake_endless, WATER_ONE_SURFACE_LIVE, sc_ladder_weight, sc_tank_port_first_hose.

## Progress
- (in progress)
- 00:35 PST: bridge of Steve1 taken; game-repair Steve1 state ok (FlowWorks copy matches the repo). sc_lake_endless's row arrived from the lane (J20261211T082006Z-810c34, PASS).
- 00:38 PST: Steve1 swapped to tier flowworks_list (22 mods) and relaunched; fixtures and the visit-13 walk save copied from Steve2's Saves into Steve1's.
- 00:40-00:46 PST: sc_ladder_weight SUCCESS, sc_tank_port_first_hose SUCCESS, WATER_ONE_SURFACE_LIVE PASS (fresh process). Rows written with visit-row. 38 of 38 checks have a PASS row of this visit.
- 00:50 PST: staging a new labelled walk save on Steve1 (the hose/network C# changed since visit 3's walk save, 823269cf8f), to be copied to ArchSmall with ArchSmall deployed to the current build.
- 00:50-00:57 PST: Steve1 restarted (fresh, untuned process); walk save FLOWWORKS_WALK_V020_VISIT4_20261211 staged by stage_walk.sh under save_guard on the calm site: 85 stations, 7 notes, 0 not done, save_guard VERIFIED, walk_twins ok (0 aftermath). Look labels: 85 changed since his last look (look_cells/FLOWWORKS_WALK_V020_VISIT4_20261211.json).
- 01:00 PST: all 86 station captures looked at on contact sheets (station 42's plank cover passing for ground is by design: its DO line asks him to find it). Nothing strange.
- 01:10 PST: ArchSmall game-repair (state ok: small list deployed on the current build); the walk save copied to ArchSmall's Saves, sha256 a9c46b32 equal on both machines.

## What ran, what failed
- 38 of 38 checks PASS on this visit, outcome SUCCESS each; the newest row of each is PASS with site_checked, game and mod_sha 823269cf8f. 35 rows come from the SteveDesktop test lane (Steve1 and Steve2); this run ran 3 on Steve1, tier flowworks_list (22 mods): sc_ladder_weight (run run_d3676a0c78), sc_tank_port_first_hose (run run_5289929009), WATER_ONE_SURFACE_LIVE (fresh process, the visit-13 walk save, four drains, all four rules PASS).
- No FAIL, no UNMEASURED, no class to give, no mod fix, no check removed, no item filed.
- 24 checks keep their PASS from an earlier visit (rerun_relation: the change since touches nothing they read). Raid scene sc_raid_finds_its_way stays PAUSED (no row).

## Owed cases
- Blind challenge cycle 2 lane-1 rows: each is decided by the check named in the brief; every such check that is among the 38 reads PASS this visit; the others keep their earlier PASS. NK_RAIDERS_FIND_THEIR_OWN_WAY: raid tests paused, no row.
- Road back (unrun.jsonl): none recorded.

## Pipeline defect fixed in the sitting
- Every agent shell's WSLENV (.claude/settings.json env) replaced SteveDesktop's own and dropped RM_DATA_ROOT/p, so scene.py and every python.exe driver-lock tool died RmDataRootUnset on Steve1 until the run re-exported it by hand. Test first: selftest_game_instance.py data_root_crosses (2 FAIL on the parent, PASS on the fix; full selftest 173 ok, 0 failed); fix: RM_DATA_ROOT/p added to settings.json WSLENV and game_instance._WSLENV.

## Setup notes
- Steve1 swapped from fw_gss_sitting (a lane job's tier) to flowworks_list with modset_builder.py; fixtures FLOWWORKS_LADDER_WEIGHT_FIXTURE, FLOWWORKS_TANK_PORT_FIXTURE(+_PLANT_SECOND_HOSE_UNCOUPLED) and FLOWWORKS_OWNER_REVIEW_VISIT13_SMALL_20261125_0957 copied into Steve1's Saves from Steve2's; their stage files were already on SteveDesktop (visit 3's map-kind gap closed).
- Game build on every row: 1.7.5028 rev893.

## Walk savegame
- D:\ClaudeWork\rimmandrake\instances\b\Saves\FLOWWORKS_WALK_V020_VISIT4_20261211.rws on ArchSmall (Archmagi), byte-identical copy on Steve1 (sha256 a9c46b32400fba311a2a56fdd278c61d02e5b92531f5cf1dd4a846c0bc47f1b7). Staged on the small list on a fresh process.
- Captures (86 PNG, not copied here): /mnt/d/ClaudeWork/rimmandrake/scratch/flowworks_live/v4r2/walk; contact sheets /mnt/d/ClaudeWork/rimmandrake/scratch/flowworks_live/v4r2/sheets. strange.jsonl: empty (nothing strange seen).

## Exit
```
ingame_rows: {sc_source_draws: pass, sc_source_refills: pass, sc_lake_endless: pass, sc_hose_look: pass, sc_one_network: pass, sc_trench_cover_pawns: pass, sc_pit_crowd: pass, sc_moat_walkers: pass, sc_islands_walker: pass, sc_walk_reload: pass, sc_walk_switch: pass, sc_walk_second_order: pass, sc_sprinkler_pump: pass, sc_faucet_drink: pass, WATER_ONE_SURFACE_LIVE: pass, LCB_LIT_CHEMFUEL_BLAST_THROWS: pass, sc_ladder_weight: pass, sc_tank_port_first_hose: pass, LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE: pass, sc_tar_sheet_fire: pass, sc_pipe_down_pit_wall: pass, sc_pool_intake_lift: pass, sc_pump_station_gain: pass, sc_two_liquids_one_network: pass, sc_network_panel: pass, sc_tank_gauges: pass, sc_fountain_loop: pass, sc_fountain_liquids: pass, sc_canal_film_crops: pass, sc_pour_spreads: pass, sc_swale_soaks: pass, sc_dig_controls: pass, sc_pit_depth_look: pass, sc_wet_sluice_face: pass, sc_hidden_body_sign: pass, sc_drawbridge_shores: pass, sc_steel_span_pawn: pass, sc_works_rebuild_turn: pass}
strange_open: 0
savegame: D:\ClaudeWork\rimmandrake\instances\b\Saves\FLOWWORKS_WALK_V020_VISIT4_20261211.rws
exit_met: true
```

## The program's reading of this record (Archmagi, where the walk build is read)
Read at 01:23 PST from a throwaway clone at origin/main 4ac59f5331 (`maturation.py next FlowWorks`):
- exit tests passing: order, version, hold, road_back_items, exit_met, build_match, unrun_run
- in-game visit 4: exit met: 62 of 62 in-game checks PASS on checked sites; savegame D:\ClaudeWork\rimmandrake\instances\b\Saves\FLOWWORKS_WALK_V020_VISIT4_20261211.rws; PAUSED: sc_raid_finds_its_way; open bars: raiders_find_their_own_way
- refused only steward_confirms (none in the request): the Conductor's act.
- On SteveDesktop the same command reads "the walk build is read on archmagi": not a fault of this record.
- Fresh read of the WSLENV fix 72db3c8978: settings.json PASS; selftest TEST GAP repaired by the reader in 4ac59f5331 (the real `env b` output now checked).
- Bridges released: Steve1 and ArchSmall FREE at 01:24 PST.
