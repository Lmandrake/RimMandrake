# Gimme Some Slack 0.4.0: test-and-stage table

Generated 2026-12-06T12:47:49-08:00 from `test_table.json` (the record; this is its read view) by the throwaway `make_test_table.py`. Stages: 2 preflight, 4-5 blind offline, 6 in-game, 8 his walk. A bar passes when every deciding test passes. Columns follow Explosive Knockback's table.

## Counts (measured)

- bars: 79
- with a deciding test runnable today (an offline test that ran, or an in-game scene whose entry exists): 79
- with every deciding test runnable today: 78
- with at least one test of any kind runnable today, supports included (proof rows whose code exists count): 79
- with an offline deciding test, all green today: 54
- decided offline only (no game needed): 2
- in-game scenes: 26 named in scenes.json plus 25 specified here; entry exists 51, absent 0
- older proof rows (supports): 181 mapped in proof_leaves.ROW_LEAVES (2 of them gravship_scene), code found for 181; last live run J20261113T075443Z-3da526 (SteveDesktop, 35aaf354ea, 2026-11-13): 156 rows, 154 PASS, FAIL M2c_no_sharp_bends and SC_no_two_cords_alike (ledger, BENCH shard); mapped rows and run rows not reconciled one to one
- offline tests: 40 built before Stage 3 (ran today: 37 PASS, 0 FAIL); 15 specified at the lock, built in Stage 3: T_SETTINGS_SWEEP_OFFLINE PASS, T_SHOCK_RULE_OFFLINE PASS, T_CORD_GEOMETRY_OFFLINE PASS, T_MAIN_THREAD_TEXTURES_OFFLINE PASS, T_STATICS_CENSUS PASS, T_SWITCH_OFF_NODE_OFFLINE PASS, T_SWITCH_LIGHT_OFFLINE PASS, T_NO_KINK_OFFLINE PASS, T_WALL_PLUG_STRAIGHT_OFFLINE PASS, T_CORD_ENTERS_HOLE_OFFLINE PASS, T_POLE_SOUTH_DRAWS_FRONT_OFFLINE PASS, T_LINE_RESTYLE_OFFLINE PASS, T_LOOK_ICONS_OFFLINE PASS, T_WALL_LAMP_LOOKS_OFFLINE PASS, T_MAST_BEHIND_TALL_SOUTH_PICTURE_OFFLINE PASS

## Bars

| bar | from | proves at | decides | supports (not proof rows) | proof rows | runnable today |
|---|---|---|---|---|---|---|
| `invisible_conduit` | record | 6 | sc_conduit_invisible | - | 7 | all |
| `cord_slack_lay` | record | 6 | T_CORE, T_CORD_GEOMETRY_OFFLINE, sc_cords_slack | T_END_HEAP, T_MATRIX, T_NO_GROUND_WIND_OFFLINE | 20 | all |
| `junction_strips` | record | 6 | T_CORE, sc_junction_strips, sc_dense_tangle | T_JUNCTION_ART, T_STRIP_ART | 11 | all |
| `connectivity_truth` | record | 6 | T_CORE, sc_true_to_grid | T_MATRIX | 54 | all |
| `break_ends_live_dead` | record | 6 | T_CORE, sc_cut_ends | T_FLIP_FRESH_OFFLINE, T_LIVE_END_SWEEP_OFFLINE | 19 | all |
| `rebuild_cost` | record | 6 | sc_rewire_cost | T_CORE | 7 | all |
| `overhead_spans` | record | 6 | sc_spans | T_CORE | 12 | all |
| `downed_spans` | record | 6 | sc_fallen_span | T_CORE | 12 | all |
| `fallen_wire_shock` | record | 6 | sc_shock, sc_shock_reach | T_SHOCK_OUTLIVES, T_SHOCK_OUTLIVES_BINDING, T_SHOCK_BITES_BINDING, T_SHOCK_RULE_OFFLINE | 8 | all |
| `wire_down_alert` | record | 6 | sc_restring | - | 7 | all |
| `restring_job` | record | 6 | sc_restring | - | 7 | all |
| `power_theft` | record | 6 | T_CORE, sc_tap_theft, sc_statics_new_game | - | 4 | all |
| `four_styles` | record | 6 | T_CORE, sc_four_looks | T_GATE, T_JUNCTION_ART, T_TEXPATH_OFFLINE, T_RIBBON_NEVER_WRAPS_OFFLINE, T_CORD_DRAW_WIRING_OFFLINE, live_cord_texture_station1 | 24 | all |
| `mod_settings` | record | 6 | T_SETTINGS_SWEEP_OFFLINE, sc_settings, sc_owner_change, sc_gravship | T_CORE, T_GATE | 39 | all |
| `pipe_pole_switch` | record | 6 | T_CORE, sc_settings | - | 34 | all |
| `gravship_connectivity` | record | 6 | sc_gravship | - | 7 | all |
| `owner_change_cut` | record | 6 | sc_owner_change | - | 3 | all |
| `game_statics_reset` | record | 6 | sc_statics_new_game | T_STATICS_CENSUS | 1 | all |
| `uninstall_clean` | record | 6 | sc_removal_consequence | - | 0 | all |
| `no_hose` | record | 4-5 | T_NO_HOSE | - | 0 | all |
| `floor_end_shock` | record | 6 | T_SHOCK_RULE_OFFLINE, sc_floor_end_shock, sc_fuel_ignition, sc_shock_reach | - | 12 | all |
| `shock_reach_setting` | both | 6 | T_SHOCK_RULE_OFFLINE, sc_shock_reach, T_SHOCK_SWITCH_OFFLINE | T_DROPPED_CORDS_AERIAL_MASTER_OFFLINE | 3 | all |
| `cords_draw_under_things` | record | 6 | T_CORE, sc_cords_under_items, sc_cords_under_items | T_FW_PIT_DRAW_CENSUS, T_CORDS_UNDER_ITEMS_OFFLINE, LOOK_STAGE8 | 54 | all |
| `cords_join_stubs_on_position_and_slope` | record | 6 | T_STUB_JOINS, T_STUB_ART_CENSUS, T_WALL_PLUG_STRAIGHT_OFFLINE, sc_stub_joins, T_SWITCH_EXIT_STRAIGHT_OFFLINE | - | 0 | all |
| `switch_off_cords_stay_connected` | record | 6 | T_SWITCH_OFF_NODE_OFFLINE, sc_switch_off_ends | - | 0 | all |
| `pole_buttons_show_icons` | record | 6 | sc_pole_icons_loaded | T_MAIN_THREAD_TEXTURES_OFFLINE | 0 | all |
| `poles_draw_in_front_when_south` | record | 6 | T_POLE_SOUTH_DRAWS_FRONT_OFFLINE, T_MAST_BEHIND_TALL_SOUTH_PICTURE_OFFLINE, sc_pole_south_of_tree | - | 0 | all |
| `no_roof_over_pole` | record | 6 | sc_no_roof_over_pole | - | 0 | all |
| `switch_light_reads_state` | record | 6 | T_SWITCH_LIGHT_OFFLINE, sc_switch_light | - | 0 | all |
| `restyle_whole_line` | record | 6 | T_LINE_RESTYLE_OFFLINE, sc_restyle_whole_line | T_LOOK_SCENES_FAKE_GAME | 0 | all |
| `look_menu_icons` | record | 6 | T_LOOK_ICONS_OFFLINE, sc_look_menu_icons | T_LOOK_SCENES_FAKE_GAME | 0 | all |
| `wall_lamp_takes_looks` | record | 6 | T_WALL_LAMP_LOOKS_OFFLINE, sc_wall_lamp_looks | T_LOOK_SCENES_FAKE_GAME | 0 | all |
| `battery_takes_looks` | record | 6 | T_GATE, sc_battery_takes_looks | - | 0 | all |
| `ship_to_ground_wire_snaps` | record | 6 | T_CORE, sc_ship_ground_wire_snaps | - | 0 | all |
| `launch_names_wires_that_snap` | record | 6 | T_LAUNCH_WARNING_OFFLINE, sc_launch_warns_snapping_wires | sc_ship_ground_wire_snaps | 0 | all |
| `launch_warning_forgets_unlinked_wire` | record | 6 | T_LAUNCH_WARNING_OFFLINE, sc_launch_warns_snapping_wires | - | 0 | all |
| `launch_warning_switch_off` | record | 6 | T_LAUNCH_WARNING_OFFLINE, sc_launch_warns_snapping_wires | T_SETTINGS_SWEEP_OFFLINE | 0 | all |
| `fallen_wire_curves_onto_ground` | record | 6 | T_FALLEN_CURVE_OFFLINE, sc_fallen_wire_curve_look | T_CORE | 0 | all |
| `shock_switch_plain` | record | 6 | T_SHOCK_SWITCH_OFFLINE, sc_shock_reach | T_SETTINGS_SWEEP_OFFLINE | 0 | all |
| `every_switch_off_vanilla_power` | record | 6 | sc_every_switch_off | T_SETTINGS_SWEEP_OFFLINE, sc_settings | 0 | all |
| `cord_enters_pipe_device_at_corner` | record | 6 | T_CORD_ENTRY_CENSUS, T_CORE, sc_cord_entry_pump | T_PUMP_ARM_GAP_OFFLINE | 0 | all |
| `rejoined_cut_wire_leaves_ground` | record | 6 | T_REJOIN_CLEARS_CUT_OFFLINE, sc_rejoin_clears_cut_wire | T_SETTINGS_SWEEP_OFFLINE, T_SEVERED_POLE_CLICKS_OFFLINE, sc_severed_pole_clicks | 0 | all |
| `retract_broken_wires_job` | record | 6 | T_RETRACT_JOB_OFFLINE, sc_wire_jobs_live | T_SETTINGS_ZERO_FOUR_OFFLINE | 0 | all |
| `link_is_colonist_job` | record | 6 | T_WIRE_JOBS_OFFLINE, sc_wire_jobs_live | T_SETTINGS_ZERO_FOUR_OFFLINE | 0 | all |
| `unlink_is_colonist_job` | record | 6 | T_WIRE_JOBS_OFFLINE, sc_wire_jobs_live | T_SETTINGS_ZERO_FOUR_OFFLINE | 0 | all |
| `shock_floor_laid_like_floor` | record | 6 | T_SHOCK_FLOOR_OFFLINE, sc_shock_floor_live | T_SETTINGS_ZERO_FOUR_OFFLINE | 0 | all |
| `shock_floor_zaps_crossers` | record | 6 | T_SHOCK_FLOOR_OFFLINE, sc_shock_floor_live | T_ZAP_RULE_OFFLINE | 0 | all |
| `zap_reads_the_body` | record | 6 | T_ZAP_RULE_OFFLINE, sc_zap_bodies_live | T_SHOCK_RULE_OFFLINE | 0 | all |
| `zap_tells_the_player` | record | 6 | T_ZAP_RULE_OFFLINE, sc_zap_bodies_live | - | 0 | all |
| `live_wire_electrifies_liquid` | record | 6 | T_CONDUCTIVE_LIQUID_OFFLINE, sc_electrified_liquid_live | T_ZAP_RULE_OFFLINE | 0 | all |
| `electrified_liquid_shown_and_cut` | record | 6 | T_CONDUCTIVE_LIQUID_OFFLINE, sc_electrified_liquid_live | - | 0 | all |
| `liquid_conducts_by_its_nature` | record | 6 | T_CONDUCTIVE_LIQUID_OFFLINE, sc_electrified_liquid_live | - | 0 | all |
| `wires_lean_with_ignition_wind` | record | 6 | T_IGNITION_WIND_SWAY_OFFLINE, sc_ignition_wind_sway_live | - | 0 | all |
| `new_switches_plain_default_on` | record | 6 | T_SETTINGS_ZERO_FOUR_OFFLINE, sc_zero_four_switches_live | T_SETTINGS_SWEEP_OFFLINE | 0 | all |
| `conduit_invisible` | tree | 6 | sc_conduit_invisible | T_GATE | 7 | all |
| `cords_lie_slack` | tree | 6 | T_CORE, T_CORD_GEOMETRY_OFFLINE, sc_cords_slack | T_MATRIX, T_END_HEAP, T_NO_GROUND_WIND_OFFLINE | 20 | all |
| `no_unforced_sharp_turn` | tree | 6 | T_CORD_GEOMETRY_OFFLINE, T_NO_KINK_OFFLINE, T_WALL_PLUG_STRAIGHT_OFFLINE, sc_no_sharp_turn | - | 2 | all |
| `cords_meet_walls_at_face` | tree | 6 | T_CORD_ENTERS_HOLE_OFFLINE, sc_walls | T_CORE, T_END_HEAP, T_WALL_FACE_OVER_LIFTED_WALL_OFFLINE, T_CORD_DRAW_WIRING_OFFLINE, live_wall_faces_station1_3 | 7 | all |
| `strip_at_every_junction` | tree | 6 | T_CORE, sc_junction_strips | T_JUNCTION_ART, T_STRIP_ART | 3 | all |
| `dense_block_tangle` | tree | 6 | T_CORE, sc_dense_tangle | T_MATRIX | 8 | all |
| `cord_shape_variation_probe` | tree | 6 | T_CORE, sc_no_repeat | - | 1 | all |
| `cords_never_repeat` | tree | 6 | T_CORE, sc_no_repeat | T_H_NO_TWO_ALIKE_SHORT | 1 | all |
| `drawing_true_to_grid` | tree | 6 | T_CORE, sc_true_to_grid, sc_cords_under_items | T_MATRIX | 54 | all |
| `cut_live_and_dead_ends` | tree | 6 | T_CORE, sc_cut_ends | T_FLIP_FRESH_OFFLINE, T_LIVE_END_SWEEP_OFFLINE | 19 | all |
| `floor_end_shocks_crossers` | tree | 6 | T_SHOCK_RULE_OFFLINE, sc_floor_end_shock | - | 7 | all |
| `no_stall_on_rewire` | tree | 6 | sc_rewire_cost | T_CORE | 7 | all |
| `spans_above_everything` | tree | 6 | sc_spans | T_CORE, T_FW_PIT_DRAW_CENSUS, T_H_KINETIC_SWAY | 12 | all |
| `fallen_span_on_ground` | tree | 6 | sc_fallen_span | T_CORE, T_H_EXPLODE_PARSE, T_LONE_POLE_BROKEN_WIRES_OFFLINE, sc_lone_pole_broken_wires | 12 | all |
| `fallen_wire_shocks_crossers` | tree | 6 | sc_shock | T_SHOCK_OUTLIVES, T_SHOCK_OUTLIVES_BINDING, T_SHOCK_BITES_BINDING, T_SHOCK_RULE_OFFLINE | 5 | all |
| `restring_cut_span` | tree | 6 | sc_restring | T_H_RESTRING_PROOF | 7 | all |
| `live_wire_lights_fuel` | tree | 6 | sc_fuel_ignition | T_IGNITION_SPARK_ROUTE_OFFLINE | 2 | all |
| `tap_steals_and_costs_goodwill` | tree | 6 | T_CORE, sc_tap_theft | - | 3 | all |
| `four_looks_one_run` | tree | 6 | T_CORE, sc_four_looks | T_GATE, T_JUNCTION_ART, T_TEXPATH_OFFLINE | 24 | all |
| `settings_switch_cleanly` | tree | 6 | T_SETTINGS_SWEEP_OFFLINE, sc_settings | T_CORE, T_GATE, T_H_AERIAL_PROBE_BATCH, T_DROPPED_CORDS_AERIAL_MASTER_OFFLINE | 34 | all |
| `gravship_keeps_connections` | tree | 6 | sc_gravship | T_KEEP_WIRES_OFF_OFFLINE | 7 | all |
| `owner_change_coils_wires` | tree | 6 | sc_owner_change | - | 3 | all |
| `statics_clear_between_games` | tree | 6 | sc_statics_new_game | T_STATICS_CENSUS | 1 | all |
| `no_hose_in_gss` | tree | 4-5 | T_NO_HOSE | - | 0 | all |
| `walk_scavenger_base` | tree | 8 | sc_save_reload_wire_down, LOOK_STAGE8 | T_H_PLAYTEST_RUNNER, T_H_SMALL_SCENES, sc_cords_under_items | 6 | some |

## Tests (offline and scenes; the 181 proof rows are in the JSON)

| test | stage | kind | file :: entry | runs today | observes |
|---|---|---|---|---|---|
| `T_CORE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 420.25s | the C# SelfTest on the production core and aerial halves against the Python oracle: graph reduction, planner, slack laying, shape no-two-alike, junction strips, |
| `T_STUB_JOINS` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 40.51s | Core/StubJoinAudit over 524 generated scenes (four looks x boxes, switches with 1-4 cords, wall/rock faces through and dead-ending, his stations 12 and 25): eac |
| `T_STUB_ART_CENSUS` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_stub_art_census.py` | PASS rc=0 0.52s | every texture under Textures/ is classed in StubArt.Census (stubbed, position only, loose end, cord); a planted unknown texture goes red; every Plug.png and Plu |
| `T_GATE` | 2 | offline | `src/RimMandrake/GimmeSomeSlack/northstar/proof_all.py` | PASS rc=0 539.97s | the offline tier O1-O8: mod files, csproj and DLL, the 26 shipped setting defaults, style art sanity with planted faults, review-round art, GPT fix shapes, lamp |
| `T_MATRIX` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/northstar_matrix/selftest.py` | PASS rc=0 8.81s | the scene matrix generator, oracle, placer and fake game: 57 checks, 17 negative controls |
| `T_NO_HOSE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_no_hose.py` | PASS rc=0 3.63s | the mod ships no hose, reel or pipe def, texture or class; a planted hose goes red |
| `T_SHOCK_OUTLIVES` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_shock_outlives_wire.py` | PASS rc=0 0.11s | a fallen wire's shock cells die with the wire (GSS_FALLEN_WIRE_FIX_SHOCK_OUTLIVES_WIRE) |
| `T_SHOCK_OUTLIVES_BINDING` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_shock_outlives_wire_binding.py` | PASS rc=0 7.28s | the live binding of the shock-outlives fix, compiled offline |
| `T_SHOCK_BITES_BINDING` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_shock_still_bites_binding.py` | PASS rc=0 0.35s | a live fallen wire still shocks after the outlives fix (binding, offline) |
| `T_END_HEAP` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_end_heap_budget.py` | PASS rc=0 0.02s | long-run end heaps stay inside the loop budget |
| `T_JUNCTION_ART` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_junction_necks.py` | PASS rc=0 0.21s | the Modern and Futuristic T/X junction PNGs: body wider than the cord, necks meet the cord |
| `T_STRIP_ART` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_strip_art.py` | PASS rc=0 0.07s | the Modern power-strip PNGs have no black fringe (his 2026-11-08 sitting) |
| `T_FW_PIT_DRAW_CENSUS` | 4-5 | offline | `src/RimMandrake/FlowWorks/selftest_flowworks_pit_draw_census.py` | PASS rc=0 0.86s | everything drawn outside the map-mesh print against FlowWorks' under-liquid law; GSS floor cords on a pit floor are faded by FloorSeen (CordUnderLiquid), overhe |
| `T_PROOF_LEAVES` | 2 | offline | `src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_proof_leaves.py` | PASS rc=0 0.14s | every proof row cites a leaf of tree.json and every leaf has a row or a live item owing it |
| `T_H_RESTRING_PROOF` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_restring_proof.py` | PASS rc=0 0.31s | harness: the M15f re-string proof path's instruments |
| `T_H_KINETIC_SWAY` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_kinetic_sway.py` | PASS rc=0 0.6s | harness: the M22 kinetic-sway proof rows, probe transport, launcher |
| `T_H_AERIAL_PROBE_BATCH` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_aerial_probe_batch.py` | PASS rc=0 0.76s | harness: the aerial mod-settings probe batch |
| `T_H_EXPLODE_PARSE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_explode_parse.py` | PASS rc=0 3.39s | harness: the explode probe's parsing against production AerialMath |
| `T_H_NO_TWO_ALIKE_SHORT` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_no_two_alike_short.py` | PASS rc=0 0.05s | harness: SC_no_two_cords_alike exempts cords under 3 cells |
| `T_H_PLAYTEST_RUNNER` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_playtest_runner.py` | PASS rc=0 0.11s | harness: the walk launcher's recipe expansion |
| `T_H_PROOF_DRIVERS` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_proof_drivers.py` | PASS rc=0 0.28s | harness: the proof drivers' false-pass fixes |
| `T_H_REVIEW_LEFTOVERS` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_review_leftovers.py` | PASS rc=0 0.59s | harness: post-approval proof-harness findings |
| `T_H_WEAKCLOSE_GUARDS` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_weakclose_guards.py` | PASS rc=0 0.02s | harness: source-shape guards for Verse-bound findings |
| `T_H_HUMAN_REVIEW` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_human_review.py` | PASS rc=0 0.2s | harness: the review map layout |
| `T_H_PROOF_ALL` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/northstar/selftest_proof_all.py` | PASS rc=0 21.77s | harness: proof_all's durability on a fake bridge |
| `T_LOOK_SCENES_FAKE_GAME` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_look_scenes.py` | PASS rc=0 0.06s | sc_restyle_whole_line, sc_look_menu_icons and sc_wall_lamp_looks (northstar/scene_rows.py) on a fake game: every program-decided row PASS on the shipped behavio |
| `T_SETTINGS_SWEEP_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_settings_sweep.py` | PASS rc=0 3.33s | the settings sweep, moved out of the game: for each key of the shipped floor table (validation.SHIPPED, 26) and each AerialSettings field, either an offline fli |
| `T_SHOCK_RULE_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/ShockRuleChecks.cs` | PASS rc=0 426.86s | the who-is-shocked rule as a pure table: line kind (floor end, downed span, FlowWorks deck cord) x live by power path at the last poll x setting (None, Only dow |
| `T_CORD_GEOMETRY_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/CordGeometryChecks.cs` | PASS rc=0 434.19s | on the oracle scenes and on the M2c junction-battery site as a lab world: every edge's drawn length is at least 1.4 times its chord, every edge over four cells  |
| `T_MAIN_THREAD_TEXTURES_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_main_thread_textures.py` | PASS rc=0 0.23s | no texture, material or graphic is fetched in a static field initializer, or in the static constructor of a class without [StaticConstructorOnStartup], anywhere |
| `T_STATICS_CENSUS` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_statics_census.py` | PASS rc=0 0.2s | every mutable static field in Source (outside SelfTest) is cleared in GssSessionReset.cs or listed immutable with a reason; planted: a new static collection not |
| `T_SWITCH_OFF_NODE_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/SwitchOffChecks.cs` | PASS rc=0 409.26s | the mod selftest reads an off power switch as a node of the cord graph with both cords ending on its stubs: no cut, live or dead end at the switch, on and off d |
| `T_SWITCH_LIGHT_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/SwitchLightChecks.cs` | PASS rc=0 3.62s | the shipped lamp rule (Core/SwitchLight) over every side/power/state/setting case (4^4 sides x closed/open x setting) and the brief's sequences (power lost whil |
| `T_NO_KINK_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/KinkChecks.cs` | PASS rc=0 25.28s | the production builder over the review map's ground-cord stations 1-4 (the probe's dump; station 3 is the build he walked) and the region round station 3 (seeds |
| `T_WALL_PLUG_STRAIGHT_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/WallPlugChecks.cs` | PASS rc=0 58.81s | the production builder over 1560 generated Modern scenes (every wall face; far-side wall lamps, devices across a wall, conduit through a wall, runs ending in on |
| `T_CORD_ENTERS_HOLE_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/HoleEntryChecks.cs` | PASS rc=0 32.1s | the production builder over runs through and into walls and rock, far-side lamps and devices across a wall, every face, one and two cords per run: every cord th |
| `T_POLE_SOUTH_DRAWS_FRONT_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_pole_south_draws_front.py` | PASS rc=0 0.68s | over the SouthDrawsFront rule (MandrakePatches) and the mast def: the mast is drawn above every plant or building north of it within its picture height and belo |
| `T_LINE_RESTYLE_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/LineRestyleChecks.cs` | PASS rc=0 471.59s | A wall lamp built before the cord follows All connected when its drawn hookup moves to the new same-net conduit end and vanilla keeps its battery parent. Genera |
| `T_LOOK_ICONS_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/LookIconChecks.cs` | PASS rc=0 3.12s | All four entries in each anchor's build and This item Restyle menus resolve to the same shared look icons through the picker wiring and anchor style defs. The o |
| `T_WALL_LAMP_LOOKS_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/WallLampLookChecks.cs` | PASS rc=0 3.9s | WallLamp is a lamp def of the picker with one style def per look, each look's texture exists for every facing it draws, read from its pixels each look's lamp ha |
| `T_MAST_BEHIND_TALL_SOUTH_PICTURE_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_mast_behind_tall_south_picture.py` | PASS rc=0 3.64s | the reverse case of the south rule: a building whose picture reaches north into a mast just north of it draws in front of the mast; the line APART BUILDING_LAYE |
| `sc_conduit_invisible` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_conduit_invisible | entry exists | no pipe drawn on any PowerConduit or WaterproofConduit cell, a cord per edge on both runs, overlay connector lines present; the HiddenConduit run owns no cord |
| `sc_cords_slack` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_cords_slack | entry exists | every edge at least 1.4 times its chord, no bend tighter than the minimum radius, an excursion off the conduit line on edges over four cells |
| `sc_no_sharp_turn` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_no_sharp_turn | entry exists | strands read greater than zero in every look (the instrument sees cords); unforced == 0 in every look, at plug and junction ends as well as mid-cord; every forc |
| `sc_walls` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_walls | entry exists | no sampled point on an impassable cell except wall-face stubs; a stub on both faces of each crossing; two plates on the pocket's dive; every cord at a wall plat |
| `sc_junction_strips` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_junction_strips | entry exists | one piece of the look's family per junction, every arm end in its socket, Modern pieces the PowerStrip art, Industrial the Junction_T/X box |
| `sc_dense_tangle` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_dense_tangle | entry exists | tangle-pile pieces over the block, crossings per cell above the sparse room's, the judge reads a tangle |
| `sc_no_repeat` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_no_repeat | entry exists | every pair above the minimum shape distance; the judge sees no repeated stamp |
| `sc_true_to_grid` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_true_to_grid | entry exists | every cord's ends on one net, one cord end per power connection, no second cable at the pump, no plug on a pipe slot; the cord reaching the dual-port device ent |
| `sc_cords_under_items` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_cords_under_items | entry exists | a floor cord under a battery, a shelf of items and furniture, dry and in a FlowWorks pit: the cord's draw altitude and queue read below the thing's, the junctio |
| `sc_cut_ends` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_cut_ends | entry exists | no edge across either gap; run one: the generator side live, the far side dead, and after switch-off both dead within one poll; run two: both ends live after th |
| `sc_rewire_cost` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_rewire_cost | entry exists | max slice under 20 ms and no frame over the bar for each lone and burst action; the touched edge's drawing current after |
| `sc_spans` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_spans | entry exists | the span's draw altitude reads above both the Pawn and Building altitude layers, sag above zero; the lamp mast's span joins the same PowerNet and its lamp reads |
| `sc_fallen_span` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_fallen_span | entry exists | each fallen wire draws cells on the ground between its anchors, at ground layer below pawns; live end sparking and dead end limp per net; the unpowered span's w |
| `sc_shock` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_shock | entry exists | hauler, visitor and the other span's re-stringer shocked; this wire's re-stringer not |
| `sc_floor_end_shock` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_floor_end_shock | entry exists | hauler 1, hauler 4, the visitor and constructor B shocked; hauler 1 shocked again with the aerial master off; with maxSparkingEnds 1 both live-end haulers shock |
| `sc_shock_reach` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_shock_reach | entry exists | the defaults read switch on, reach All; All: the floor-end and fallen-wire haulers shocked; Only downed lines: the fallen-wire hauler shocked, the floor-end hau |
| `sc_restring` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_restring | entry exists | alert lists both the cut anchor and the grounded one; each jump centres the camera on the listed anchor's cell; the job runs at the cut anchor; after it the spa |
| `sc_tap_theft` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_tap_theft | entry exists | power flows from their net into ours only; the daily call with the clamp seen costs that faction the per-day setting, and the call after the removal costs nothi |
| `sc_four_looks` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_four_looks | entry exists | each run's members report one style, and the four runs' cord texture paths and junction defs all differ; a judge agent given the four captures in grayscale (art |
| `sc_settings` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_settings | entry exists | each feature's observable state changes with its switch and returns on flip-back, no restart: drip loops drawn or not at a mast; slideUnder off makes the dual-p |
| `sc_gravship` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_gravship | entry exists | switch on: the aboard span is still linked after landing and the true-to-grid read passes; switch off: the aboard span is down after landing (no link between th |
| `sc_save_reload_wire_down` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_save_reload_wire_down | entry exists | after a load of a save with a wire down, the cords, the floor ends, the span, the fallen halves and the lamps read as before the save and true to the grid |
| `sc_shock_restring` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_shock_restring | entry exists | the hauler is shocked crossing the sparking end; the re-stringer is not; after the re-string power flows and no one is shocked |
| `sc_owner_change` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_owner_change | entry exists | switch on: no link from the middle mast to either mast of ours, the sweep's cut count equals the two links cut, the message shown, the middle mast unpowered by  |
| `sc_fuel_ignition` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_fuel_ignition | entry exists | live and switch on: fire on the fallen wire's puddle cell and none on the floor end's puddle cell; switch off: no fire; wire dead: no fire |
| `sc_statics_new_game` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_statics_new_game | entry exists | game 1 lists the tap and both picks, holds printed-section keys and strand names, and prices the fallen wire's cells under its map id; the new quicktest starts  |
| `sc_removal_consequence` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_removal_consequence | entry exists | the consequence is written down: which defs drop and what errors log |
| `sc_stub_joins` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/northstar/live_stub_joins.py` :: main | entry exists | on his review map (save GSS_OWNER_LOOK_20261116) the probe joins: runs Core/StubJoinAudit on the live pieces of every station: stubs off line or slope, bare stu |
| `sc_battery_takes_looks` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/review/close_020_stations.py` :: st34_battery_follows_run | entry exists | a battery on a run of each look reads that look (ConduitStyles cstyles probe), a battery lying east-west on an Industrial run reads Industrial, and 'Restyle, al |
| `sc_ship_ground_wire_snaps` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/northstar/gravship_scene.py` :: GS4_ground_wire_snaps_at_launch | entry exists | a gravship launch with a wire from its pole to an anchor left on the ground: one fallen half at the ground anchor once the ship's things have lifted, the other  |
| `sc_switch_off_ends` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_switch_off_ends | entry exists | the AerialProbe ends:/endkind: probe on an off power switch finds no live or dead cut end within 1.5 cells of it |
| `sc_pole_icons_loaded` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_pole_icons_loaded | entry exists | after a cold load Player.log holds no 'Tried to get a resource ... from a different thread' line for UI/Commands/TryReconnect, UI/Designators/Cancel or any Gimm |
| `sc_pole_south_of_tree` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_pole_south_of_tree | entry exists | a capture of a pole south of a tree and one north of it: the south pole is drawn in front, the north one behind |
| `sc_no_roof_over_pole` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_no_roof_over_pole | entry exists | auto-roof and a build-roof designation over a mast cell form no roof and the refusal names the pole; a god-mode roof still cuts the spans |
| `sc_switch_light` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_switch_light | entry exists | two batteries, an in-line power switch: the GSS probe switchlights reads the lamp dark with no power, green closed and powered, red open and powered, dark after |
| `sc_restyle_whole_line` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_restyle_whole_line | entry exists | a line of floor cords, a power switch, two poles with an overhead span, a wall bracket and a hooked lamp, all Industrial: All connected on the far pole to Futur |
| `sc_look_menu_icons` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_look_menu_icons | entry exists | a capture of the build menu's look choice and of the Restyle menu: each look shows its own icon, the same picture in both menus |
| `sc_wall_lamp_looks` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: scene_wall_lamp_looks | entry exists | wall lamps on a wall in each look beside a standing lamp, captured at play zoom; a restyle of the line they hook to repaints them as it does the standing lamp;  |
| `LOOK_STAGE8` | 8 | look | `None` | entry ABSENT | his walk of a scavenger base on his full list, with a mid-way reload |
| `T_CONDUCTIVE_LIQUID_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 420.25s | the shipped conductivity contract (RM_ConductivityExtension: None/Weak/Water/Strong; default IsWater && extinguishesFire -> Water, else None; malformed extensio |
| `T_CORDS_UNDER_ITEMS_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_cords_under_items.py` | PASS rc=0 0.22s | Offline half of sc_cords_under_items (GimmeSomeSlack 0.1.0, bar cords_draw_under_things, owner by card 2026-11-14). No game: the scene's entry imports and is wi |
| `T_CORD_DRAW_WIRING_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_cords_draw_on_one_seven.py` | SPECIFIED | Ribbon and RibbonInto print through the cut (s.U, no summed u); every wall-face print site takes FaceAltitude.Of over WallFaceLift; the Patches names WallFaceLi |
| `T_CORD_ENTRY_CENSUS` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_cord_entry_census.py` | PASS rc=0 0.06s | the census of the cord-entry contract on the defs of Gimme Some Slack and FlowWorks: red for a powered item with pipe connections that declares no cord entry, a |
| `T_DROPPED_CORDS_AERIAL_MASTER_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_dropped_cords_ignore_aerial_master.py` | PASS rc=0 0.02s | Another mod's dropped live cord is not an overhead line: the overhead-lines master switch must not silence it. |
| `T_FALLEN_CURVE_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 3.98s | the shipped fallen-wire shape on open and blocked ground, swept over wire lengths, directions, strand counts and shape seeds: on open ground no turn sharper tha |
| `T_FLIP_FRESH_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_flip_fresh.py` | PASS rc=0 0.02s | live_flip_fresh.py's verdict, and that the mod's dirty-event patch sends a liveness flip to the on/off-screen rule. |
| `T_H_SMALL_SCENES` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_small_scenes.py` | PASS rc=0 0.23s | harness: save_wire_down, tap_goodwill and gravship_scene against a fake game; each planted fault red, the shipped behaviour green; sc_walk is gone and its seven |
| `T_H_WIRE_CLICK_FIXTURE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_wire_click_fixture.py` | PASS rc=0 ?s | harness: the fixture of validation_aerial.py --wire-clicks lone; its cell trial clicks the dead pole b's cell and wants only the cord toward b taken, so the cor |
| `T_IGNITION_SPARK_ROUTE_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 3.98s | Ignition conversion (work that adds no bar, supports live_wire_lights_fuel): against a fixture of Ignition's SubmitFireAttempt entry point, live-wire ignition r |
| `T_IGNITION_WIND_SWAY_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 3.98s | the shipped wire lean against fake Ignition wind vectors: wires lean in the cross-span component of Ignition's wind direction, reverse when bearing rotates 180  |
| `T_KEEP_WIRES_OFF_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 420.25s | the keep-wires switch on the value that the one flight does not fly: with it off the aboard span is removed at take-off and the landing skips auto-link; the tes |
| `T_LAUNCH_WARNING_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 3.98s | the shipped launch rule (the one AerialMath.PlanRemoval that the take-off uses) against a fake map: anchors aboard and on the ground, spans up and cut, both kee |
| `T_LIVE_END_SWEEP_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_live_end_sweep.py` | PASS rc=0 94.09s | RIMMANDRAKE_INVENT_SLACK_LIVE_END_GREEN_BY_THIN_MARGIN: the live cut end's mathematics, swept offline, as a permanent check. |
| `T_LONE_POLE_BROKEN_WIRES_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 ?s | The rules find fallen cords without a linked partner, keep the Unlink gizmos, and select the cord by dead cell or all such cords by self-click. Unlink all and h |
| `T_NO_GROUND_WIND_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_no_ground_wind.py` | PASS rc=0 0.05s | Offline: wind never moves a ground cord (RIMMANDRAKE_CLEAN_SLACK_SWAY_POLE_WIRES_ONLY_NOT_CONDUIT). |
| `T_PUMP_ARM_GAP_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 ?s | A cord stays between the pipe arms inside a corner-entry device. The cases lay the cord over and beside conduit from all four sides, on a through run, and on br |
| `T_REJOIN_CLEARS_CUT_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 3.98s | the shipped rule AerialMath.CutSpansRejoined, run as CompAerialAnchor.TryLink runs it (add the link, take down each span the rule returns): three anchors A, B,  |
| `T_RETRACT_JOB_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 3.98s | the shipped retract rule against a fake map: broken wires on a pole whose far pole is standing in range, standing out of range, destroyed, or flown to another m |
| `T_RIBBON_NEVER_WRAPS_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/UvRunChecks.cs` | SPECIFIED | a cord ribbon is cut where u crosses a whole number (Core/UvRun.cs): every vertex u in [0,1], each sampling the texel Repeat would, every point kept, runs joine |
| `T_SETTINGS_ZERO_FOUR_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 420.25s | the three new plain on/off switches in AerialSettings (wire work as colonist job, shock floors, live wires electrify liquid): all default true, save/load roundt |
| `T_SEVERED_POLE_CLICKS_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 ?s | LinkClick accepts the cut partner from either end, keeps ordinary link refusals and takes the restore branch. The Verse binding uses Restring to set the span up |
| `T_SHOCK_FLOOR_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 3.98s | the shipped shock-floor rules on a fake net: cell-by-cell buildable def unlocked by Electricity, carries power like conduit, adopts its run's look across all fo |
| `T_SHOCK_SWITCH_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/ShockSwitchChecks.cs` | PASS rc=0 420.25s | the shipped settings against saved values: fresh settings read switch on, reach All; a saved None loads as switch off, reach All; a saved Only downed lines or A |
| `T_SPAN_ENDS_ON_INSULATORS_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gss_span_ends_on_insulators.py` | PASS rc=0 ?s | each look's outer span attach points (PoleGeometryTable.Insulators, left and right) against the wired pole PNG by its own rule: 20 rows under the point an insul |
| `T_SWITCH_EXIT_STRAIGHT_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/SwitchExitChecks.cs` | PASS rc=0 ?s | the production builder on his review map's ground-cord stations 1-4 (owner_look_20261116.json: each look's in-line switch) and on 384 generated station-3 builds |
| `T_TEXPATH_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_texpath.py` | PASS rc=0 0.03s | RIMMANDRAKE_TRACE_GSS_ILLEGAL_PATH_ONLY_ON_FIRST_START: every texture the mod asks for by a path it builds goes through SafeTex (Source/SafeTex.cs, Source/Core/ |
| `T_WALL_FACE_OVER_LIFTED_WALL_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/FaceAltitudeChecks.cs` | SPECIFIED | with the Patches mod's South-draws-front lifting walls, every wall-face piece (plate, outlet, lead, seated plug, hanging tail) prints over its wall and the row' |
| `T_WIRE_JOBS_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 420.25s | the shipped wire-order state machine (planned link, pending unlink, working, done, cancelled, save/load roundtrip): a planned link carries no power until finish |
| `T_ZAP_RULE_OFFLINE` | 4-5 | offline | `src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py` | PASS rc=0 3.98s | the shipped shared zap outcome table over body class (humanoid, person-sized animal, very large animal, mechanoid/mechanical), body size, weak vs healthy heart, |
| `live_cord_texture_station1` | 6 | live_probe | `src/RimMandrake/GimmeSomeSlack/live_probes/cord_texture_capture.py` | entry ABSENT | the Scrapper cords of walk station 1 show their strip picture's bands (light-independent band share over six strand-only areas, at the owner's zoom rootSize 8.4 |
| `live_wall_faces_station1_3` | 6 | live_probe | `src/RimMandrake/GimmeSomeSlack/live_probes/wall_face_over_wall_live.py` | entry ABSENT | the hole plates (station 1) and the Modern wall outlets with seated plugs (station 3) show on their wall where the cord enters (the plate band against a plain b |
| `sc_cord_entry_pump` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/live_probes/cord_entry_pump_live.py` :: cord_entry_pump_live | entry exists | A FlowWorks pump over conduit and a pump fed by a side lead. Measure both the footprint crossing and clearance from the pipe arms inside the cell. A vanilla Hea |
| `sc_electrified_liquid_live` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` :: EL1_live_wire_in_water_and_sea | entry exists | on the small list (no FlowWorks needed): a live wire end in vanilla fresh water electrifies connected water cells, crackles visibly across its reach, names the  |
| `sc_every_switch_off` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: ST5_every_switch_off_vanilla_power | entry exists | every feature switch of the mod off on a loaded colony of the small list: a battery, a generator, a lamp and a conduit line built by the scene; the lamp is powe |
| `sc_fallen_wire_curve_look` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` :: FW_fallen_wire_curves_on_open_ground | entry exists | two masts killed on the small list: one wire falls on open ground, one beside a wall that forces a turn; a capture of each at play zoom; a judge that did not ma |
| `sc_ignition_wind_sway_live` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` :: IW1_wires_lean_with_ignition_wind | entry exists | on the joint GimmeSomeSlack+Ignition small list: with Ignition weather forcing set to two opposite bearings and a calm segment, an overhead span leans in the sa |
| `sc_launch_warns_snapping_wires` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/northstar/gravship_scene.py` :: GS5_launch_dialog_names_snapping_wires | entry exists | a launch-ready gravship whose pole is wired to an anchor on the ground, plus a cut span and an aboard-to-aboard span as controls: the launch dialog's actual tex |
| `sc_lone_pole_broken_wires` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` :: wire_clicks | entry exists | A mast with fallen cords of two destroyed partners offers usable Unlink controls. A hand-link to a replacement coils the old fallen cords. |
| `sc_rejoin_clears_cut_wire` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/review/station_048_rejoin.py` :: main | entry exists | walk station 48 staged as the player meets it: a battery and west mast A, east mast C 16 cells away, A-C linked and cut at its middle (both halves fall, the wes |
| `sc_severed_pole_clicks` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` :: wire_clicks | entry exists | Unlink wire and Link wire each target a cut partner still on the map. |
| `sc_shock_floor_live` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` :: SF1_shock_floor_live_and_dead | entry exists | on the small list, NO raid: a shock floor patch laid cell by cell on a powered grid through a power switch, checked across the four looks (capture at play zoom  |
| `sc_wire_jobs_live` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` :: WJ1_link_unlink_retract_jobs | entry exists | on the small list: (1) Link wire between two poles shows a planned wire carrying no power until a colonist finishes stringing it, and a second planned link canc |
| `sc_zap_bodies_live` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` :: ZB1_zap_bodies_and_messages | entry exists | on the small list: a healthy colonist, a weak-heart colonist, a very large animal (elephant/thrumbo) and a mechanoid each cross a live wire; the healthy colonis |
| `sc_zero_four_switches_live` | 6 | live_minimal | `src/RimMandrake/GimmeSomeSlack/validation.py` :: ST6_zero_four_switches_live | entry exists | on a loaded colony of the small list: flip each of the three new switches off in turn and back on without reloading: wire-jobs off makes link/unlink/retract ins |

## Held look statements placed

- `design/RimMandrake/validation_holding/owner_look_defects_2026-11-12.md` row 34, "Here is a screenshot of a GSS connector unfortunately showing up through the battery it should be beneath in a pit." -> bars cords_draw_under_things; test T_CORE (slideunder: under) + T_FW_PIT_DRAW_CENSUS + sc_cords_under_items (in scenes.json since 2026-11-14) (stage 4-5 then 6, defect; offline checks (run today) + in-game draw-order read (owed); bar added by his card 2026-11-14)
- `design/RimMandrake/validation_holding/owner_look_defects_2026-11-12.md` row 36, "The wires are also above the items and furniture otherwise, likely all the same problem." -> bars cords_draw_under_things; test T_CORE (slideunder: under) + sc_cords_under_items (in scenes.json since 2026-11-14) (stage 4-5 then 6, as row 34)
- `design/RimMandrake/validation_holding/owner_look_defects_2026-11-13.md` row 16, "[Image #8] Also, the GSS cables are now correctly below the items." -> bars cords_draw_under_things; test sc_cords_under_items (in scenes.json since 2026-11-14) keeps it so (stage 6, approval: the regression the in-game read guards; bar added by his card 2026-11-14)
- `infrastructure/state/ledger/events/OWNER.jsonl` row OWNER:1795233641482676326, "You know with respect to the switch issue with gss showing disconnection the switch should have some illuminated indicator on it showing whether it is open or closed but always powered (green Vs red) vs unpowered (no glow). That would help with the user awareness part. Please make that so." -> bars switch_light_reads_state; test T_SWITCH_LIGHT_OFFLINE + sc_switch_light (stage 4-5 then 6, request, 0.1.1: bar added by his card 2026-11-20 (OWNER:1795244532644873616))
- `infrastructure/state/ledger/events/OWNER.jsonl` row OWNER:1795387443867018723, "Both Flow Works need the "change everything on this line" (for flow works items) and GSS needs "change everything on this line" (for GSS items). They don't need to change each other's items though. Each mod can handle only its own, that's ok." -> bars restyle_whole_line; test T_LINE_RESTYLE_OFFLINE + sc_restyle_whole_line (stage 4-5 then 6, request, 0.2.0 MINOR: bar restyle_whole_line)
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 1, "row 1 of the walk record's His points table" -> bars switch_off_cords_stay_connected; test T_SWITCH_OFF_NODE_OFFLINE (stage 4-5 then 6, defect; 0.1.1 bar (RIMMANDRAKE_SEAT_SLACK_CORDS_IN_OFF_SWITCH_NOT_CUT))
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 2, "row 2 of the walk record's His points table" -> bars four_looks_one_run; test T_CORE (stage 4-5 then 6, approval)
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 3, "row 3 of the walk record's His points table" -> bars four_looks_one_run; test T_CORE (stage 4-5 then 6, approval)
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 4, "row 4 of the walk record's His points table" -> bars fallen_span_on_ground, downed_spans; test (the bar's own deciders) + (the bar's own deciders) (stage 4-5 then 6, approval)
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 5, "row 5 of the walk record's His points table" -> bars ; test - (stage -, art of another mod: RIMMANDRAKE_ABSORB_EXTRA_EXPLOSION_EFFECTS_OWN_FLECKS (Explosive Knockback), no GSS bar)
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 6, "row 6 of the walk record's His points table" -> bars no_unforced_sharp_turn, cords_lie_slack; test T_CORD_GEOMETRY_OFFLINE + T_CORE (stage 4-5 then 6, approval)
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 7, "row 7 of the walk record's His points table" -> bars ; test - (stage -, request, next version: RIMMANDRAKE_CUT_SLACK_REVIEW_STATIONS_NOBODY_READS (VERSION.json caveats))
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 8, "row 8 of the walk record's His points table" -> bars junction_strips, cords_join_stubs_on_position_and_slope; test T_CORE + T_STUB_JOINS (stage 4-5 then 6, approval)
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 9, "row 9 of the walk record's His points table" -> bars pole_buttons_show_icons; test (the bar's own deciders) (stage 4-5 then 6, defect; 0.1.1 bar (RIMMANDRAKE_LOAD_SLACK_POLE_ICONS_ON_MAIN_THREAD))
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 10, "row 10 of the walk record's His points table" -> bars look_menu_icons; test T_LOOK_ICONS_OFFLINE (stage 4-5 then 6, request; 0.2.0 bar look_menu_icons (RIMMANDRAKE_WIRE_STYLE_ICONS_INTO_EVERY_LOOK_MENU))
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 11, "row 11 of the walk record's His points table" -> bars ; test - (stage -, request; the battery's home is Machine Looks by the design pass (design/specs/2026-11-20-vanilla-electrical-art-home/design.md), not a GSS bar: RIMMANDRAKE_STYLE_SLACK_BATTERY_LIKE_THE_LAMP)
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 12, "row 12 of the walk record's His points table" -> bars ; test - (stage -, art, held by RIMMANDRAKE_DESIGN_HOME_FOR_VANILLA_ELECTRICAL_ART)
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 13, "row 13 of the walk record's His points table" -> bars poles_draw_in_front_when_south; test T_POLE_SOUTH_DRAWS_FRONT_OFFLINE (stage 4-5 then 6, defect; 0.1.1 bar (RIMMANDRAKE_DRAW_SLACK_POLES_IN_FRONT_WHEN_SOUTH))
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 14, "row 14 of the walk record's His points table" -> bars no_roof_over_pole; test (the bar's own deciders) (stage 4-5 then 6, defect; 0.1.1 bar (RIMMANDRAKE_BLOCK_SLACK_ROOF_OVER_POLE_KEEP_THE_CUT))
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 15, "row 15 of the walk record's His points table" -> bars wall_lamp_takes_looks; test T_WALL_LAMP_LOOKS_OFFLINE (stage 4-5 then 6, request; the wall lamp is a 0.2.0 bar (wall_lamp_takes_looks); the other machines go to Machine Looks (RIMMANDRAKE_DESIGN_HOME_FOR_VANILLA_ELECTRICAL_ART))
- `design/RimMandrake/validation_holding/gss_walk_20261120.md` row 16, "row 16 of the walk record's His points table" -> bars ; test - (stage -, approval of the whole mod: the 0.1.0 pass (e1d9c3c042))

## The five judge corrections (rm-coverage-judge-1794599377), checked against the current text

- g1 (sc_floor_end_shock): text present True; applied 910f69411e (Designer run rm-role-designer-1794600246); no judge has read it since
- g2 (sc_floor_end_shock|sc_fuel_ignition|sc_shock_reach): text present True; applied 910f69411e (Designer run rm-role-designer-1794600246); no judge has read it since
- g3 (sc_no_sharp_turn): text present True; applied 910f69411e (Designer run rm-role-designer-1794600246); no judge has read it since
- g4 (sc_owner_change): text present True; applied 910f69411e (Designer run rm-role-designer-1794600246); no judge has read it since
- g5 (sc_statics_new_game): text present True; applied 910f69411e (Designer run rm-role-designer-1794600246); no judge has read it since

## The settings sweep, moved offline

settings_switch_cleanly and mod_settings: the flip-and-return of every switch and the patch-to-switch map are decided offline by T_SETTINGS_SWEEP_OFFLINE (specified); T_CORE already flips the aerial switches and the pipe-pole kind rule offline (SwitchFlipChecks). sc_settings keeps only what needs the renderer and the live Harmony instance: master off and on restoring vanilla conduit and lamp art without a restart, and the applied-patch list read at runtime. The leaf's text is not edited.
