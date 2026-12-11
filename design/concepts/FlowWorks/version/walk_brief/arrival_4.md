# FlowWorks 0.2.0 walk brief

written_by: program

## What to open

Open save `FLOWWORKS_0.2.0_WALK_LABELLED`.

Grid key (x, z, width, height)

| mod | station | name | cells (x, z, w, h) |
|---|---|---|---|
| FlowWorks | 1 | Very large pit, many shapes | 14, 15, 35, 35 |
| FlowWorks | 2 | Dry 0.5 m hole | 56, 18, 3, 3 |
| FlowWorks | 3 | Dry 1 m hole | 61, 18, 3, 3 |
| FlowWorks | 4 | Dry 1.5 m hole | 66, 18, 3, 3 |
| FlowWorks | 5 | Dry 2 m hole | 71, 18, 3, 3 |
| FlowWorks | 6 | Dry 4 m hole | 76, 18, 3, 3 |
| FlowWorks | 7 | Dry 8 m hole | 81, 18, 3, 3 |
| FlowWorks | 8 | Dig a hole yourself | 56, 26, 5, 3 |
| FlowWorks | 26 | Sluice shut E-W | 14, 58, 5, 5 |
| FlowWorks | 27 | Sluice shut N-S | 21, 58, 5, 5 |
| FlowWorks | 28 | Sluice open | 28, 58, 5, 5 |
| FlowWorks | 31 | The moat | 56, 52, 12, 26 |
| FlowWorks | 60 | Steel, Scrapper | 14, 159, 6, 3 |
| FlowWorks | 61 | Steel, Industrial | 22, 159, 6, 3 |
| FlowWorks | 62 | Steel, Modern | 30, 159, 6, 3 |
| FlowWorks | 63 | Steel, Futuristic | 38, 159, 6, 3 |
| FlowWorks | 64 | N-S Scrapper | 52, 164, 3, 6 |
| FlowWorks | 65 | N-S Industrial | 57, 164, 3, 6 |
| FlowWorks | 66 | N-S Modern | 62, 164, 3, 6 |
| FlowWorks | 67 | N-S Futuristic | 67, 164, 3, 6 |
| FlowWorks | 78 | Walk under and over a bridge | 85, 140, 8, 9 |
| FlowWorks | 83 | A hose beside a pipe | 100, 150, 21, 11 |
| FlowWorks | 86 | Fill a hole yourself | 56, 34, 5, 4 |
| FlowWorks | 87 | Tank gauges | 140, 60, 14, 3 |
| FlowWorks | 88 | Network panel | 140, 70, 14, 4 |
| FlowWorks | 89 | Two pours | 140, 80, 20, 11 |
| FlowWorks | 90 | Bodies under tar | 140, 108, 16, 6 |
| FlowWorks | 91 | Pipe across a pit | 175, 61, 17, 6 |
| FlowWorks | 92 | Buried pipe in a cut | 175, 69, 17, 6 |
| FlowWorks | 93 | Three fountains | 175, 100, 16, 9 |
| FlowWorks | 94 | Four fountain liquids | 175, 112, 19, 9 |
| FlowWorks | 95 | Works, three grades | 200, 100, 20, 12 |
| FlowWorks | 96 | Works turned four ways | 200, 116, 29, 15 |
| FlowWorks | 97 | Five drawbridges | 215, 140, 12, 26 |

## What changed since his last look

- Scope: version/next_version/scope_proposal_0.2.0.md as his answer cut it (the block at its top): every entry the page marks IN, less what needs Ignition, plus the raid block as the last bar
- New bars: pipe_follows_pit_floor_and_wall, buried_pipe_shows_and_exposes, pool_intake_feeds_pump, bigger_pump_serves_more, set_liquid_per_tank_and_outlet, monitor_opens_network_panel, tank_side_shows_fill_and_liquid, fountain_runs_and_returns, fountain_liquid_reads_by_motion, canal_film_crops_drink, pour_spreads_inspect_tells, swale_soaks_and_enriches, rain_fills_open_moat_and_tank, dig_fill_repair_in_one_place, pit_depth_reads_beside_pawn, water_reaches_shut_sluice_face, hidden_body_shows_still_sign, drawbridge_clean_shores_and_looks, steel_bridge_pawn_planted, deployed_reel_hides_feed, works_on_approved_footprints, feature_switches_plain_by_conditions, mod_named_earth_and_water, raiders_find_their_own_way.
- Other changes: the rename of the restored grade of the four works from Repaired to Refurbished in files, defs and labels (his words of about 9:22 PM PST 2026-11-30); bar works_on_approved_footprints reads the player-facing name, the grated bridge's description leads with what the grate does: liquids drain through it and fire rises up through it (page, Steel and heavy bridge pictures), a pawn below a bridge drowns by the right depth: ExitInReach no longer reads the deck's height (page, Older defects), industrial ruins scatter on the declared mod list: the hidden Environmental Hazards dependency leaves RM_LiquidWorksScatter.xml (page, Older defects), a refused spill remainder stays in circulation or dries, never a puddle that overstays (HandOverTakenCells; page, Older defects; with the film), the scene trace, reset and digest hooks in RELEASE (RIMMANDRAKE_BUILD_MOD_TRACE_AND_RESET_HOOKS_BY_REFLECTION), the real-caller tests for reach across a pit and target selection (fw_melee_across_lip; fw_raid_stall_reach runs with the raid bar), RIMMANDRAKE_PIN_FLOWWORKS_FOUR_UNWATCHED_LAWS_FOR_ZERO_TWO: drill power when off, liquid coating, the fetch-fire window and key; the toss range and relight tests stay FlowWorks' (the tossed flame stays), the walk stations owed: a deployed reel of each look and a pawn on each east-west steel span, plus a pit wall pair and the wet sluice, the prepared art picks that still need a draw or a def, the shared emblems in the look menus (icon mapping shared with Gimme Some Slack), the remaining placeholder art, the repaired (now Refurbished) tar refinery clamp across its facings (RIMMANDRAKE_FIX_TAR_REFINERY_REPAIRED_CLAMP_GRIPS_THREE_FACINGS), excavation tick cost measured on the current build before any fix (EXCAVATION_COMPONENT_DIAGNOSE_TICK_SPIKES), the trace of the raider who left a drained moat, and the jump-gear dressing by capability, under the raid bar (RIMMANDRAKE_TRACE_FLOWWORKS_HELD_RAIDER_LEFT_DRAINED_MOAT, RIMMANDRAKE_FIND_STAR_WARS_JUMP_PACK_ELSE_MAKE_ONE_BLACKSTAR_WEARS), the overspill switch ships on once the film passes its walk (polish L11), the polish lines tagged '0.2.0: IN' on version/polish.md (100 at the opening): each builder takes the lines that name the files its work touches.
- Recorded walk findings: `design/concepts/FlowWorks/version/walk_brief/walk_5_result.json`.

## Known, not fixed: you need not report these

- Bar `raiders_find_their_own_way` is open; its raid scene is paused: sc_raid_finds_its_way.
- FlowWorks 0.2.0 TO HIS EYE: 0.
- `blind_challenge` is asserted by the Conductor, not run again: asserted by the Conductor on 2026-12-11 3:39 PM PST, not run again (passed on 690ca0029980c87a at 2026-12-09 7:33 PM PST).
- Checks without a current passing row: none recorded.

## What I noticed first

Use the grid key to find the stations in order.

## Bars and deciding checks

- `inv_dig_depth` — T_DIG, PY_FLOWWORKS_REVIEW1022_EXCAVATION, T_WALL_FACES, PY_FLOWWORKS_FLAT_SHADOW, sc_dig_and_read
- `inv_flow_level` — T_LEVEL, PY_FLOWWORKS_KERNEL_ORACLE, PY_FLOWWORKS_ONE_WATER_NUMBER, PY_FLOWWORKS_FLOOD_HOUR_CADENCE, sc_fill_front, sc_one_surface
- `inv_stock` — T_STOCK, PY_FLOWWORKS_POND_OUTLET_FRACTIONAL, PY_PUMP_DRAW_CONSERVES, sc_source_draws, sc_source_refills, sc_lake_endless
- `inv_overflow_sheet` — T_SHEET, PY_FLOWWORKS_SHEET_DROWN_MESSAGE
- `inv_liquid_roster` — T_ROSTER, PY_LIQUID_DEFS_HAZARDS, PY_WATER_TERRAINS_NAME_LIQUID, PY_LAVA_ROW, PY_FLOWWORKS_HOT_WET_TERRAIN, sc_fill_tiers
- `inv_fire` — T_FIRE, PY_FLOWWORKS_FUEL_MOAT, sc_canal_fire, sc_tar_sheet_fire
- `inv_slime` — T_SLIME, sc_slime
- `inv_pits` — T_PIT_DRAW, PY_FLOWWORKS_PIT_DRAW_CENSUS, PY_FLOWWORKS_PIT_FLOOR_GROUND, PY_FLOWWORKS_REVIEW1022_SUPERDEEP, T_PIT_COVER, PY_FLOWWORKS_COVER_BREAKS, PY_SPIKE_FLOAT32_PARITY, sc_pit_reads, sc_covered_pit
- `inv_pit_access` — T_PIT_ACCESS, PY_FLOWWORKS_DRAFTED_MOVE_PIT, PY_FLOWWORKS_PIT_TRAVEL_TAGS, sc_ways_out
- `inv_doors` — T_DOORS, PY_FW_GATE_LIFT, sc_sluice
- `inv_bridges` — T_BRIDGES, PY_FLOWWORKS_DRAWBRIDGE_POSE, PY_FLOWWORKS_SUSPENSION_LINKED, sc_hung_bridge
- `inv_trench_cover` — T_TRENCH, sc_trench_cover_pawns
- `inv_swim` — T_SWIM, PY_SWIM_SHORE_REACH, sc_pawn_height
- `inv_hoses` — T_HOSE, PY_HOSE_OFFLINE, PY_HOSE_PORTS, PY_HOSE_LAY_SETTLE, PY_HOSE_FITTINGS, sc_hose_look, T_TANK_DRAWN_PORT_OFFLINE, sc_tank_port_first_hose
- `inv_liquid_net` — T_NET, PY_PUMP_STATION_PORTS, PY_FLOWWORKS_TANK_DRINK_RECHECK, PY_PIPE_SEAT, sc_one_network
- `inv_converters` — T_CONVERT
- `inv_bottles_thirst` — T_THIRST, PY_WATER_NOT_FOOD, PY_NATIVES_DRINK_OWN_WATER
- `inv_drilling` — T_DRILL
- `inv_sprinklers` — T_SPRINKLER
- `inv_rivers` — T_RIVER, PY_FLOWWORKS_RIVERS, PY_FLOWWORKS_RIVER_COLORS, PY_WEIR_INSTALLED, sc_river
- `inv_map_controls` — T_MAP_CONTROLS, sc_source_draws
- `inv_quarry` — T_QUARRY, sc_dig_finds
- `inv_settings` — T_SETTINGS_SWEEP_OFFLINE, PY_SETTINGS_REGISTRY, PY_SETTINGS_SEARCH, PY_FLOWWORKS_NORTHSTAR, PY_VALIDATION_V2_OFFLINE, sc_walk_switch
- `inv_looks` — T_UNDERLIQUID, PY_FLOWWORKS_UNDERLIQUID_PARITY, PY_LIQUID_LOOK_TUNE, PY_FLOWWORKS_TANK_SHADOW, T_STYLES, PY_FW_OFFLINE_ART, PY_LIQUID_LOOKS, PY_FLOWWORKS_PIPE_POLE_ART, T_WALL_FACES, PY_FLOWWORKS_FLAT_SHADOW, LOOK_BLIND_READER
- `inv_prison_no_bed` — T_PRISON, T_PRISON_CARE_OFFLINE, sc_hole_prison
- `inv_toss_flame` — T_TOSS_FLAME_OFFLINE, sc_toss_flame
- `inv_geyser_tub` — T_GEYSER_TUB, PY_FLOWWORKS_GEYSER_TUB, sc_geyser_tub
- `inv_liquid_coating` — T_LIQUID_COATING_OFFLINE, sc_coating_wash
- `inv_ladder_breaks_under_heavy` — T_LADDER_WEIGHT, sc_ladder_weight
- `pipe_follows_pit_floor_and_wall` — T_PIPE_PIT_ROUTE_OFFLINE, sc_pipe_down_pit_wall
- `buried_pipe_shows_and_exposes` — T_PIPE_PIT_ROUTE_OFFLINE, sc_pipe_down_pit_wall
- `pool_intake_feeds_pump` — T_PUMP_LIFT_OFFLINE, sc_pool_intake_lift
- `bigger_pump_serves_more` — T_PUMP_LIFT_OFFLINE, sc_pump_station_gain
- `set_liquid_per_tank_and_outlet` — T_LIQUID_PICKER_OFFLINE, sc_two_liquids_one_network
- `monitor_opens_network_panel` — T_LIQUID_PICKER_OFFLINE, sc_network_panel
- `tank_side_shows_fill_and_liquid` — T_TANK_GAUGE_OFFLINE, sc_tank_gauges
- `fountain_runs_and_returns` — T_FOUNTAIN_LOOP_OFFLINE, sc_fountain_loop
- `fountain_liquid_reads_by_motion` — T_FOUNTAIN_LOOK_OFFLINE, sc_fountain_liquids
- `canal_film_crops_drink` — T_FILM_OFFLINE, sc_canal_film_crops
- `pour_spreads_inspect_tells` — T_FILM_OFFLINE, sc_pour_spreads
- `swale_soaks_and_enriches` — T_SWALE_FLOOR_OFFLINE, sc_swale_soaks
- `rain_fills_open_moat_and_tank` — T_RAIN_COLLECT_OFFLINE, sc_rain_fills_moat
- `dig_fill_repair_in_one_place` — T_DIG_CONTROLS_OFFLINE, sc_dig_controls
- `pit_depth_reads_beside_pawn` — T_PIT_LOOK_OFFLINE, sc_pit_depth_look
- `water_reaches_shut_sluice_face` — T_SLUICE_FACE_OFFLINE, sc_wet_sluice_face
- `hidden_body_shows_still_sign` — T_UNDER_LIQUID_SIGN_OFFLINE, sc_hidden_body_sign
- `drawbridge_clean_shores_and_looks` — T_DRAWBRIDGE_LOOK_OFFLINE, sc_drawbridge_shores
- `steel_bridge_pawn_planted` — T_RAILING_LAYER_OFFLINE, sc_steel_span_pawn
- `deployed_reel_hides_feed` — T_REEL_PORT_OFFLINE, sc_reel_deployed
- `works_on_approved_footprints` — T_WORKS_FOOTPRINT_OFFLINE, sc_works_rebuild_turn
- `feature_switches_plain_by_conditions` — T_CONVERSION_OFFLINE, T_SETTINGS_SWEEP_OFFLINE, sc_every_switch_off
- `mod_named_earth_and_water` — T_MOD_NAME_OFFLINE
- `raiders_find_their_own_way` — T_RAID_CHOICES_OFFLINE, sc_raid_finds_its_way
- `canal_reads_as_dug` — T_DIG, PY_FLOWWORKS_REVIEW1022_EXCAVATION, T_WALL_FACES, PY_FLOWWORKS_FLAT_SHADOW, sc_dig_and_read, LOOK_BLIND_READER
- `fill_flows_along_canal` — T_LEVEL, PY_FLOWWORKS_KERNEL_ORACLE, PY_FLOWWORKS_ONE_WATER_NUMBER, PY_FLOWWORKS_FLOOD_HOUR_CADENCE, sc_fill_front
- `fill_level_legible` — T_UNDERLIQUID, PY_FLOWWORKS_UNDERLIQUID_PARITY, PY_LIQUID_LOOK_TUNE, PY_FLOWWORKS_TANK_SHADOW, sc_fill_tiers, LOOK_BLIND_READER
- `one_still_surface` — T_LEVEL, PY_FLOWWORKS_KERNEL_ORACLE, PY_FLOWWORKS_ONE_WATER_NUMBER, PY_FLOWWORKS_FLOOD_HOUR_CADENCE, sc_one_surface
- `source_pays_and_refills` — T_STOCK, PY_FLOWWORKS_POND_OUTLET_FRACTIONAL, PY_PUMP_DRAW_CONSERVES, sc_source_draws, sc_source_refills, sc_lake_endless
- `canal_fire_burns_back` — T_FIRE, PY_FLOWWORKS_FUEL_MOAT, sc_canal_fire, sc_tar_sheet_fire
- `slime_holds_the_crossing` — T_SLIME, sc_slime
- `pawn_height_follows_depth` — T_SWIM, PY_SWIM_SHORE_REACH, sc_pawn_height
- `pit_reads_as_hole` — T_PIT_DRAW, PY_FLOWWORKS_PIT_DRAW_CENSUS, PY_FLOWWORKS_PIT_FLOOR_GROUND, PY_FLOWWORKS_REVIEW1022_SUPERDEEP, T_PIT_LABEL, sc_pit_reads, LOOK_BLIND_READER
- `covered_pit_springs` — T_PIT_COVER, PY_FLOWWORKS_COVER_BREAKS, PY_SPIKE_FLOAT32_PARITY, sc_covered_pit, LOOK_BLIND_READER
- `ways_in_and_out` — T_PIT_ACCESS, PY_FLOWWORKS_DRAFTED_MOVE_PIT, PY_FLOWWORKS_PIT_TRAVEL_TAGS, sc_ways_out
- `sluice_drains_on_command` — T_DOORS, PY_FW_GATE_LIFT, sc_sluice, LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE
- `hose_reads_as_hose` — T_HOSE, PY_HOSE_OFFLINE, PY_HOSE_PORTS, PY_HOSE_LAY_SETTLE, PY_HOSE_FITTINGS, sc_hose_look, LOOK_BLIND_READER, T_TANK_DRAWN_PORT_OFFLINE, sc_tank_port_first_hose
- `one_liquid_network` — T_NET, PY_PUMP_STATION_PORTS, PY_FLOWWORKS_TANK_DRINK_RECHECK, PY_PIPE_SEAT, sc_one_network
- `trench_gives_cover` — T_TRENCH, sc_trench_cover_pawns
- `hung_bridge_spans` — T_BRIDGES, PY_FLOWWORKS_DRAWBRIDGE_POSE, PY_FLOWWORKS_SUSPENSION_LINKED, sc_hung_bridge, LOOK_BLIND_READER
- `ice_cuts_and_melts` — T_ICE, sc_ice
- `river_flows_endless` — T_RIVER, PY_FLOWWORKS_RIVERS, PY_FLOWWORKS_RIVER_COLORS, PY_WEIR_INSTALLED, sc_river
- `moat_drains_and_burns` — sc_moat_walkers, sc_hole_prison, sc_sluice, sc_toss_flame, LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE
- `drained_hole_is_a_prison` — T_PRISON, T_PRISON_CARE_OFFLINE, sc_hole_prison
- `toss_flame_from_rim` — T_TOSS_FLAME_OFFLINE, sc_toss_flame
- `island_bridges_trap_and_fail` — T_BRIDGES, PY_FLOWWORKS_DRAWBRIDGE_POSE, PY_FLOWWORKS_SUSPENSION_LINKED, sc_islands_walker
- `no_liquid_on_open_ground` — T_SHEET, PY_FLOWWORKS_SHEET_DROWN_MESSAGE, T_LEVEL, PY_FLOWWORKS_KERNEL_ORACLE, PY_FLOWWORKS_ONE_WATER_NUMBER, PY_FLOWWORKS_FLOOD_HOUR_CADENCE, sc_dig_and_read
- `no_full_source_after_draw` — T_STOCK, PY_FLOWWORKS_POND_OUTLET_FRACTIONAL, PY_PUMP_DRAW_CONSERVES, sc_source_draws
- `no_snared_standing` — T_PIT_DRAW, PY_FLOWWORKS_PIT_DRAW_CENSUS, PY_FLOWWORKS_PIT_FLOOR_GROUND, PY_FLOWWORKS_REVIEW1022_SUPERDEEP, sc_pit_reads
- `no_impossible_plumbing` — T_NET, PY_PUMP_STATION_PORTS, PY_FLOWWORKS_TANK_DRINK_RECHECK, PY_PIPE_SEAT, T_HOSE, PY_HOSE_OFFLINE, PY_HOSE_PORTS, PY_HOSE_LAY_SETTLE, PY_HOSE_FITTINGS, sc_one_network
- `walk_moat_season` — sc_walk_reload, sc_walk_switch, sc_walk_second_order
