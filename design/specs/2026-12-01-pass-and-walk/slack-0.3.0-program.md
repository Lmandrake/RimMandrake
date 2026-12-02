# GimmeSomeSlack 0.3.0 walk brief

written_by: program

## What to open

Open save `GSS_030_SECOND_LOOK_20261201_115620`.

Grid key (x, z, width, height)

| mod | station | name | cells (x, z, w, h) |
|---|---|---|---|
| GimmeSomeSlack | 47 | 47_cord_enters_pump_at_corner | 28, 93, 22, 9 |
| GimmeSomeSlack | 48 | 48_rejoined_cut_wire_leaves_ground | 16, 41, 24, 11 |

## What changed since his last look

- Scope: version/next_version/scope_proposal_0.3.0.md, every entry that still has work; the cord fix of RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE (built at ac9d96bf60, b1c4092b41) inside it
- New bars: launch_names_wires_that_snap, launch_warning_forgets_unlinked_wire, launch_warning_switch_off, fallen_wire_curves_onto_ground, shock_switch_plain, every_switch_off_vanilla_power, cord_enters_pipe_device_at_corner.
- Other changes: the single flight for the wiring test: T_KEEP_WIRES_OFF_OFFLINE (offline, red on a planted fault that ignores the switch), then the gravship scene flies once with keep wires on (page entry 'Use a single flight to check the wiring rules'), poles that wait for their auto-link in one tick link as one chain, not in pairs (RM_MapComponent_Aerial.cs link queue; polish.md, fresh read of 8c13ce0390), the ship's stump of a snapped wire lies toward its partner after a ship lands turned (CompAerialAnchor.cs launchSnapped keeps an unturned map offset), a battery that touches its run only through another battery takes the run's look (ConduitStyles.cs lamp hook), with the cords master switch off, a switch shows no baked glow (SwitchLightDraw.cs), at the Connected reach, the look menu of a lamp that wears its own look marks its own look, not the run's (ConduitStylePicker.cs), the battery art pass: the painted gauge window of each look lined up with the vanilla charge bar, and the Modern case's north and east depth made level (page entry LATER and the art judge's note; polish.md).

## Known, not fixed: you need not report these

- Checks without a current passing row: `sc_conduit_invisible`, `sc_cords_slack`, `sc_no_sharp_turn`, `sc_walls`, `sc_junction_strips`, `sc_dense_tangle`, `sc_no_repeat`, `sc_true_to_grid`, `sc_cords_under_items`, `sc_cut_ends`, `sc_rewire_cost`, `sc_spans`, `sc_fallen_span`, `sc_shock`, `sc_floor_end_shock`, `sc_shock_reach`, `sc_restring`, `sc_tap_theft`, `sc_four_looks`, `sc_settings`, `sc_gravship`, `sc_save_reload_wire_down`, `sc_shock_restring`, `sc_owner_change`, `sc_fuel_ignition`, `sc_removal_consequence`, `sc_stub_joins`, `sc_battery_takes_looks`, `sc_ship_ground_wire_snaps`, `sc_switch_off_ends`, `sc_pole_icons_loaded`, `sc_pole_south_of_tree`, `sc_no_roof_over_pole`, `sc_switch_light`, `sc_restyle_whole_line`, `sc_look_menu_icons`, `sc_wall_lamp_looks`, `P_MX_D00_n1_S0`, `P_MX_D05_n10_S1`, `P_MX_D10_n100_S2`, `P_MX_D15_n1000_S3`, `P_MX_C00_empty`, `P_MX_F00_T0_S0`, `P_MX_F04_T1_S0`, `P_MX_F11_T2_S3`, `P_MX_F13_T3_S1`, `P_MX_F18_T4_S2`, `P_MX_F21_T5_S1`, `P_MX_F25_T6_S1`, `P_MX_F30_T7_S2`, `P_MX_F33_T8_S1`, `P_MX_F39_T9_S3`, `P_MX_F42_T10_S2`, `P_MX_F47_T11_S3`, `P_MX_F51_T12_S3`, `P_MX_F54_T13_S2`, `P_MX_F56_T14_S0`, `P_MX_F60_T15_S0`, `P_MX_A04_N3_R12_fallen`, `P_MX_A05_N3_R19_up`, `P_MX_A06_N5_R6_fallen`, `P_MX_A07_N5_R12_up`, `P_MX_A08_N5_R19_cut`, `P_MX_A09_N2_R6_cut`, `P_MX_A10_N2_R12_fallen`, `P_MX_A11_N2_R19_up`, `P_MX_A12_N3_R6_fallen`, `P_M1_conduit_transparent`, `P_M1_cords_exist`, `P_M1_node_census`, `P_M1c_end_pieces`, `P_M1h_cords_drawn_into_holes`, `P_M2b_no_vertex_unwalkable`, `P_M2c_no_sharp_bends`, `P_M6_overlay_lines_intact`, `P_M5_local_invalidation`, `P_M8_break_two_ends_live_dead`, `P_M2_cords_only_within_net`, `P_B1_rope_settle`, `P_B6_tangle_lit_strips`, `P_B3c_spark_rides_whip`, `P_B3_whip_live_ends`, `P_SW3_break_readout_off_no_glow_no_whip`, `P_SW4_sparks_only_overlay_shut_no_glow`, `P_B4b_sparks_thrown_ticking`, `P_B4c_spark_intensity_scales_downed`, `P_B4d_spark_budget_shared_visible_first`, `P_M1e_machine_on_inwall_run_draws_a_cord`, `P_M1f_machine_on_hidden_conduit_draws_none`, `P_B7_ground_cords_never_sway`, `P_B5_selection_highlight`, `P_SW1_highlight_off_draws_no_ring`, `P_SW2_lod_off_far_zoom_draws_full`, `P_B8_lod_far_zoom`, `P_B9_cutscene_guard_idle`, `P_B6b_strips_dark_when_dead`, `P_M10_tangle_threshold_setting`, `P_M11_dive_through_setting`, `P_M12a_slide_under_off_plug_on_cell_centre`, `P_M12b_slide_under_on_plug_off_centre`, `P_B13_hidden_conduit_hookup_not_drawn`, `P_SW5_hide_hookup_off_leaves_vanilla_wire`, `P_SW6_needless_loops_off_reaches_builder`, `P_P1B_perf_rebuild`, `P_A8_same_frame_dirty_not_dropped`, `P_ST1_styles_textures_load`, `P_ST2_switch_changes_textures`, `P_ST3_extcord_colour_modes`, `P_ST4_settings_roundtrip`, `P_ST5_restore_default_and_master`, `P_M8c_source_off_reads_dead_250`, `P_M7_off_restores_vanilla`, `P_M7b_on_again_invisible`, `P_M13a_linked_one_net_across_gap`, `P_M13b_far_consumer_powered`, `P_M13c_unlink_two_nets_relink_one`, `P_M13d_refusals`, `P_M13e_hostile_mast_not_autolinked`, `P_R1_span_altitude_above_pawns_below_blueprints`, `P_R2_spans_and_heads_drawn`, `P_M14_gap_control_without_fix`, `P_M14a_remove_middle_both_ends_resolve`, `P_M14b_dead_pole_drops_live_and_dead_cords`, `P_M14c_live_tip_glows`, `P_M15_explosion_cuts_span`, `P_M15a_wire_down_alert_lists_cut`, `P_M15b_restring_rejoins`, `P_M15c_wire_down_alert_clears_on_restring`, `P_M15e_restring_is_a_colonist_job`, `P_M15f_restring_joined_run_one_look`, `P_M15d_diagonal_cut_halves_meet_on_line`, `P_R3_sway_proxy`, `P_R3b_sway_looks_each_draw`, `P_M19_tap_drains_one_way`, `P_M19n_taps_off_control`, `P_M19m_tap_mixed_net_connects_own_conduit`, `P_PT_daily_call_unseen_costs_nothing`, `P_PT_daily_call_seen_costs_goodwill`, `P_PT_daily_call_removed_costs_nothing`, `P_M17_owner_change_cuts_cross_owner_wires`, `P_M20a_fallen_wire_shock_flip`, `P_M20b_fallen_wire_knockback_flip`, `P_M20c_fallen_wire_ignites_flip`, `P_M20e_shock_cells_die_with_wire`, `P_M20d_keep_wires_setting_roundtrip`, `P_M21a_cut_wires_on_owner_change_off_keeps_link`, `P_M21b_cut_wires_on_owner_change_on_cuts_link`, `P_M21c_drip_loops_off_plain_curve`, `P_M21d_drip_loops_on_loop_samples`, `P_M22a_kinetic_sway_on_swings_never_cuts`, `P_M22b_kinetic_sway_off_does_nothing`, `P_M21e_keep_wires_on_gravship_off_setting_state`, `P_M21f_keep_wires_on_gravship_on_setting_state`, `P_S1_pick_reaches_blueprint`, `P_S2_blueprint_frame_building`, `P_S3_god_mode`, `P_S4_copy_carries_look`, `P_S5_reinstall_keeps_look`, `P_S8_legacy_unstyled_draws_default`, `P_S8b_legacy_joined_to_styled_stores_look`, `P_S6_spans_in_pole_look`, `P_S9a_two_runs_two_styles`, `P_S9b_bridge_largest_wins`, `P_S9c_split_keeps_styles`, `P_S9d_restyle_and_materials`, `P_S10_legacy_default_materials`, `P_S11_lamp_master_off_vanilla`, `P_S12a_D1_legacy_run_one_look`, `P_S12b_D7_bulk_spawn_cost`, `P_S12c_D5_multilink_one_frame`, `P_S12e_batched_links_merge`, `P_S7_save_load_styles`, `P_S12d_D4_pending_queue_save`, `P_SC_doorway_run_is_one_cord`, `P_SC_cut_never_powered_both_dead`, `P_SC_cut_battery_each_side_both_live`, `P_SC_bend_draws_no_joint_tee_draws_one`, `P_SC_sparse_room_no_tangle`, `P_SC_cords_all_slack`, `P_SC_no_two_cords_alike`, `P_SC_restring_drafted_no_job`, `P_SC_restring_work_scheduler_takes_it`, `P_SC_splicer_spared_bystander_shocked`, `P_SC_dead_wire_shocks_nobody`, `P_SC_floor_end_live_shocks`, `P_SC_floor_end_dead_spares`, `P_SC_floor_end_cord_behind_spares`, `P_SC_floor_end_unfinished_run_bites`, `P_SC_floor_end_bites_aerial_master_off`, `P_SC_floor_end_every_end_over_spark_budget`, `P_SC_floor_end_fixer_spared_other_builder_shocked`, `P_SC_shock_reach_default_all`, `P_SC_shock_reach_three_values`, `P_SC_shock_switch_default_on`, `P_SC_shock_switch_off_keeps_reach`, `P_SC_shock_reach_deck_cord_per_value`, `P_SC_dead_wire_lights_no_fuel`, `P_SC_under_battery_dry`, `P_SC_under_item_stack_dry`, `P_SC_under_furniture_dry`, `P_SC_under_junction_piece_dry`, `P_SC_under_liquid_pit`, `P_SC_cord_end_one_kind`, `P_SC_box_stub_slope`, `P_D1_zero_tick_rereads_same`, `P_D2_fresh_builder_same`, `P_SL1_save_landed_new_file_only`, `P_SL2_save_names_no_class_of_ours`, `P_SL3_after_load_census_equal`, `P_WD_save_before_cut_refused`, `P_WD_reload_true_to_grid`, `P_WD_reload_live_dead_ends_equal`, `P_Z_log_budget`, `P_SC_statics_clear_between_games`, `P_GS1_keep_wires_on_gravship_on_aboard_span_flies`, `P_GS1_keep_wires_on_gravship_off_aboard_span_taken_down`, `P_GS2_prelaunch_cords_fail_on_landed_map`, `P_GS3_auto_link_on_keep_wires_off_span_stays_down`, `sc_cord_entry_pump`, `sc_every_switch_off`, `sc_fallen_wire_curve_look`, `sc_launch_warns_snapping_wires`, `sc_rejoin_clears_cut_wire`, `sc_severed_pole_clicks`, `sc_lone_pole_broken_wires`.
- Walked-build evidence is recorded in `design/concepts/GimmeSomeSlack/version/passes/0.3.0.json` (283 checks without evidence, 67 bars without a certificate).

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
- `cords_join_stubs_on_position_and_slope` — T_STUB_JOINS, T_STUB_ART_CENSUS, T_WALL_PLUG_STRAIGHT_OFFLINE, sc_stub_joins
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
- `fallen_wire_curves_onto_ground` — T_FALLEN_CURVE_OFFLINE, sc_fallen_wire_curve_look
- `shock_switch_plain` — T_SHOCK_SWITCH_OFFLINE, sc_shock_reach
- `every_switch_off_vanilla_power` — sc_every_switch_off
- `cord_enters_pipe_device_at_corner` — T_CORD_ENTRY_CENSUS, T_CORE, sc_cord_entry_pump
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
- `rejoined_cut_wire_leaves_ground` — T_REJOIN_CLEARS_CUT_OFFLINE, sc_rejoin_clears_cut_wire
