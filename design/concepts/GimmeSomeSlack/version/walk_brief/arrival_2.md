# GimmeSomeSlack 0.4.0 walk brief

written_by: program

## What to open

Open save `GSS_040_GROUPED_WALK`.

Grid key (x, z, width, height)

| mod | station | name | cells (x, z, w, h) |
|---|---|---|---|
| GimmeSomeSlack | 1 | ground_cords_modern | 16, 30, 18, 9 |
| GimmeSomeSlack | 2 | industrial_pole_wire_ends | 16, 63, 26, 37 |
| GimmeSomeSlack | 3 | wall_lamps_four_looks | 16, 124, 66, 40 |
| GimmeSomeSlack | 4 | cord_enters_pump_at_corner | 106, 30, 22, 9 |
| GimmeSomeSlack | 5 | rejoined_cut_wire_leaves_ground | 106, 63, 24, 11 |
| GimmeSomeSlack | 6 | fallen_wire_curves_onto_ground | 154, 30, 33, 18 |
| GimmeSomeSlack | 7 | shock_floor_zaps_crossers | 154, 72, 20, 9 |
| GimmeSomeSlack | 8 | live_wire_electrifies_water | 154, 105, 32, 21 |
| GimmeSomeSlack | 9 | wire_work_is_a_colonist_job | 211, 30, 26, 12 |

## What changed since his last look

- Scope: version/next_version/scope_proposal_0.4.0.md: all five 0.3.0 walk asks, Ignition wind and spark conversion, and the polish lines still true at 2026-12-06
- New bars: retract_broken_wires_job, link_is_colonist_job, unlink_is_colonist_job, shock_floor_laid_like_floor, shock_floor_zaps_crossers, zap_reads_the_body, zap_tells_the_player, live_wire_electrifies_liquid, electrified_liquid_shown_and_cut, liquid_conducts_by_its_nature, wires_lean_with_ignition_wind, new_switches_plain_default_on.
- Other changes: Ignition spark conversion: with Ignition loaded, live-wire fuel ignition routes through Ignition's IgnitionLaw (SubmitFireAttempt, cause 'live wire') for both vanilla fuel and FlowWorks liquid; falls back to 0.3.0 behaviour when Ignition is absent (T_IGNITION_SPARK_ROUTE_OFFLINE supports live_wire_lights_fuel), span ribbon UV cut for RimWorld 1.7 (RM_MapComponent_Aerial.cs Ribbon, AerialMaterials.cs Tiled; polish.md 2026-12-04), Modern live cut end per cord colour (CordMaterials.cs ColourSlots FrayLive; polish.md 2026-12-04), Industrial pole painted cable stubs erased by art install with a judge, then rerun wire_pole_art.py and its check (Textures/RimMandrake/GimmeSomeSlack/Aerial/Styles/Industrial/AerialMast.png and AerialMastTop.png; polish.md 2026-12-04), auto-link queue wires simultaneous poles as one chain instead of pairs (RM_MapComponent_Aerial.cs; polish.md 2026-11-24), ship's snapped-wire stump rotates when a gravship lands turned (CompAerialAnchor.cs launchSnapped; polish.md 2026-11-24), hand-read exercises.json lists replacing the 24 entries derived by narrow_exercises.py (polish.md).

## Known, not fixed: you need not report these

- GimmeSomeSlack 0.4.0 TO HIS EYE: 0.
- Checks without a current passing row: none recorded.

## What I noticed first

Use the grid key to find the stations in order.

## Bars and deciding checks

- `invisible_conduit` — sc_conduit_invisible
- `cord_slack_lay` — T_CORE, T_CORD_GEOMETRY_OFFLINE, sc_cords_slack
- `junction_strips` — T_CORE, sc_junction_strips, sc_dense_tangle
- `connectivity_truth` — T_CORE, sc_true_to_grid
- `break_ends_live_dead` — T_CORE, sc_cut_ends
- `rebuild_cost` — sc_rewire_cost
- `overhead_spans` — sc_spans
- `downed_spans` — sc_fallen_span
- `fallen_wire_shock` — sc_shock, sc_shock_reach
- `wire_down_alert` — sc_restring
- `restring_job` — sc_restring
- `power_theft` — T_CORE, sc_tap_theft, sc_statics_new_game
- `four_styles` — T_CORE, sc_four_looks
- `mod_settings` — T_SETTINGS_SWEEP_OFFLINE, sc_settings, sc_owner_change, sc_gravship
- `pipe_pole_switch` — T_CORE, sc_settings
- `gravship_connectivity` — sc_gravship
- `owner_change_cut` — sc_owner_change
- `game_statics_reset` — sc_statics_new_game
- `uninstall_clean` — sc_removal_consequence
- `no_hose` — T_NO_HOSE
- `floor_end_shock` — T_SHOCK_RULE_OFFLINE, sc_floor_end_shock, sc_fuel_ignition, sc_shock_reach
- `shock_reach_setting` — T_SHOCK_RULE_OFFLINE, sc_shock_reach, T_SHOCK_SWITCH_OFFLINE
- `cords_draw_under_things` — T_CORE, sc_cords_under_items, sc_cords_under_items
- `cords_join_stubs_on_position_and_slope` — T_STUB_JOINS, T_STUB_ART_CENSUS, T_WALL_PLUG_STRAIGHT_OFFLINE, sc_stub_joins, T_SWITCH_EXIT_STRAIGHT_OFFLINE
- `switch_off_cords_stay_connected` — T_SWITCH_OFF_NODE_OFFLINE, sc_switch_off_ends
- `pole_buttons_show_icons` — sc_pole_icons_loaded
- `poles_draw_in_front_when_south` — T_POLE_SOUTH_DRAWS_FRONT_OFFLINE, T_MAST_BEHIND_TALL_SOUTH_PICTURE_OFFLINE, sc_pole_south_of_tree
- `no_roof_over_pole` — sc_no_roof_over_pole
- `switch_light_reads_state` — T_SWITCH_LIGHT_OFFLINE, sc_switch_light
- `restyle_whole_line` — T_LINE_RESTYLE_OFFLINE, sc_restyle_whole_line
- `look_menu_icons` — T_LOOK_ICONS_OFFLINE, sc_look_menu_icons
- `wall_lamp_takes_looks` — T_WALL_LAMP_LOOKS_OFFLINE, sc_wall_lamp_looks
- `battery_takes_looks` — T_GATE, sc_battery_takes_looks
- `ship_to_ground_wire_snaps` — T_CORE, sc_ship_ground_wire_snaps
- `launch_names_wires_that_snap` — T_LAUNCH_WARNING_OFFLINE, sc_launch_warns_snapping_wires
- `launch_warning_forgets_unlinked_wire` — T_LAUNCH_WARNING_OFFLINE, sc_launch_warns_snapping_wires
- `launch_warning_switch_off` — T_LAUNCH_WARNING_OFFLINE, sc_launch_warns_snapping_wires
- `fallen_wire_curves_onto_ground` — T_FALLEN_CURVE_OFFLINE, T_FALLEN_TOUCHDOWN_ROUND, sc_fallen_wire_curve_look
- `shock_switch_plain` — T_SHOCK_SWITCH_OFFLINE, sc_shock_reach
- `every_switch_off_vanilla_power` — sc_every_switch_off
- `cord_enters_pipe_device_at_corner` — T_CORD_ENTRY_CENSUS, T_CORE, sc_cord_entry_pump
- `rejoined_cut_wire_leaves_ground` — T_REJOIN_CLEARS_CUT_OFFLINE, sc_rejoin_clears_cut_wire
- `retract_broken_wires_job` — T_RETRACT_JOB_OFFLINE, sc_wire_jobs_live
- `link_is_colonist_job` — T_WIRE_JOBS_OFFLINE, sc_wire_jobs_live
- `unlink_is_colonist_job` — T_WIRE_JOBS_OFFLINE, sc_wire_jobs_live
- `shock_floor_laid_like_floor` — T_SHOCK_FLOOR_OFFLINE, sc_shock_floor_live
- `shock_floor_zaps_crossers` — T_SHOCK_FLOOR_OFFLINE, sc_shock_floor_live
- `zap_reads_the_body` — T_ZAP_RULE_OFFLINE, sc_zap_bodies_live
- `zap_tells_the_player` — T_ZAP_RULE_OFFLINE, sc_zap_bodies_live
- `live_wire_electrifies_liquid` — T_CONDUCTIVE_LIQUID_OFFLINE, sc_electrified_liquid_live
- `electrified_liquid_shown_and_cut` — T_CONDUCTIVE_LIQUID_OFFLINE, sc_electrified_liquid_live
- `liquid_conducts_by_its_nature` — T_CONDUCTIVE_LIQUID_OFFLINE, sc_electrified_liquid_live
- `wires_lean_with_ignition_wind` — T_IGNITION_WIND_SWAY_OFFLINE, sc_ignition_wind_sway_live
- `new_switches_plain_default_on` — T_SETTINGS_ZERO_FOUR_OFFLINE, sc_zero_four_switches_live
- `conduit_invisible` — sc_conduit_invisible
- `cords_lie_slack` — T_CORE, T_CORD_GEOMETRY_OFFLINE, sc_cords_slack
- `no_unforced_sharp_turn` — T_CORD_GEOMETRY_OFFLINE, T_NO_KINK_OFFLINE, T_WALL_PLUG_STRAIGHT_OFFLINE, sc_no_sharp_turn
- `cords_meet_walls_at_face` — T_CORD_ENTERS_HOLE_OFFLINE, sc_walls
- `strip_at_every_junction` — T_CORE, sc_junction_strips
- `dense_block_tangle` — T_CORE, sc_dense_tangle
- `cord_shape_variation_probe` — T_CORE, sc_no_repeat
- `cords_never_repeat` — T_CORE, sc_no_repeat
- `drawing_true_to_grid` — T_CORE, sc_true_to_grid, sc_cords_under_items
- `cut_live_and_dead_ends` — T_CORE, sc_cut_ends
- `floor_end_shocks_crossers` — T_SHOCK_RULE_OFFLINE, sc_floor_end_shock
- `no_stall_on_rewire` — sc_rewire_cost
- `spans_above_everything` — sc_spans
- `fallen_span_on_ground` — sc_fallen_span
- `fallen_wire_shocks_crossers` — sc_shock
- `restring_cut_span` — sc_restring
- `live_wire_lights_fuel` — sc_fuel_ignition
- `tap_steals_and_costs_goodwill` — T_CORE, sc_tap_theft
- `four_looks_one_run` — T_CORE, sc_four_looks
- `settings_switch_cleanly` — T_SETTINGS_SWEEP_OFFLINE, sc_settings
- `gravship_keeps_connections` — sc_gravship
- `owner_change_coils_wires` — sc_owner_change
- `statics_clear_between_games` — sc_statics_new_game
- `no_hose_in_gss` — T_NO_HOSE
- `walk_scavenger_base` — sc_save_reload_wire_down, LOOK_STAGE8
