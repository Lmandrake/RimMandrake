# Live plan: GimmeSomeSlack 0.4.0

The smallest set of dense scenarios that decides every locked bar, written after the build and the offline tests are complete and before any live test (`CLAUDE.md` §The test is built with the item; the live tests come last). One scenario stages one place where many bars act at the same time. Write each PASS and FAIL reading before the run. No scenario stages a raid.

version: 0.4.0

## Scenarios

| scenario | runs | bars | PASS reads | FAIL reads |
|---|---|---|---|---|
| `workshop_floor_and_looks` | sc_conduit_invisible, sc_cords_slack, sc_no_sharp_turn, sc_walls, sc_junction_strips, sc_dense_tangle, sc_no_repeat, sc_cut_ends, sc_rewire_cost, sc_four_looks, sc_stub_joins, sc_switch_off_ends, sc_switch_light, sc_restyle_whole_line, sc_look_menu_icons, sc_wall_lamp_looks, sc_battery_takes_looks, sc_zero_four_switches_live, sc_every_switch_off | invisible_conduit, conduit_invisible, cord_slack_lay, cords_lie_slack, no_unforced_sharp_turn, cords_meet_walls_at_face, junction_strips, strip_at_every_junction, dense_block_tangle, cord_shape_variation_probe, cords_never_repeat, break_ends_live_dead, cut_live_and_dead_ends, rebuild_cost, no_stall_on_rewire, four_styles, four_looks_one_run, cords_join_stubs_on_position_and_slope, switch_off_cords_stay_connected, switch_light_reads_state, restyle_whole_line, look_menu_icons, wall_lamp_takes_looks, battery_takes_looks, new_switches_plain_default_on, every_switch_off_vanilla_power | All floor-cord, look, switch, lamp, battery, stub-join, rewire-cost and 0.4.0 switch rows read PASS on tier gimmesomeslack with 0 new Player.log errors: conduits invisible, cords slack without unforced kinks and entering wall/rock holes, all four looks and Modern colours distinct, switch light green/red/dark, restyle whole line repaints connected GSS pieces only, 0.4.0 switches toggle live on current map, every switch off restores vanilla power. | Any row reads FAIL or UNMEASURED, a conduit draws vanilla line while enabled, an unforced kink or bare stub appears, a switch off draws cut ends, a wall lamp/battery misses its run look, a 0.4.0 switch ignores flip-off/on, or any new Player.log error fires. |
| `aerial_yard_and_wire_jobs` | sc_spans, sc_fallen_span, sc_fallen_wire_curve_look, sc_pole_icons_loaded, sc_pole_south_of_tree, sc_no_roof_over_pole, sc_restring, sc_wire_jobs_live, sc_rejoin_clears_cut_wire, sc_tap_theft, sc_statics_new_game, sc_owner_change | overhead_spans, spans_above_everything, downed_spans, fallen_span_on_ground, fallen_wire_curves_onto_ground, pole_buttons_show_icons, poles_draw_in_front_when_south, no_roof_over_pole, wire_down_alert, restring_job, restring_cut_span, retract_broken_wires_job, link_is_colonist_job, unlink_is_colonist_job, rejoined_cut_wire_leaves_ground, power_theft, tap_steals_and_costs_goodwill, owner_change_cut, owner_change_coils_wires | All aerial span, fallen curve, pole-icon, south-draws-front, no-roof, restring, wire-jobs (Planned unpowered until done, Unlinking powered until done, cancel works), retract (clears out-of-range/destroyed/orphan broken wires with 0 shocks to retracting colonist, alert clears), rejoin, power-theft and owner-change rows read PASS on tier gimmesomeslack with 0 new Player.log errors. | Any row reads FAIL or UNMEASURED, a Planned wire carries power early, a retracting colonist is shocked by the wires he retracts or leaves broken wires on ground, a roof builds over a mast without refusal, a south pole draws behind a northern tree, or any new Player.log error fires. |
| `shock_and_liquid_yard` | sc_shock_floor_live, sc_zap_bodies_live, sc_floor_end_shock, sc_fuel_ignition, sc_shock_reach, sc_shock, sc_electrified_liquid_live | shock_floor_laid_like_floor, shock_floor_zaps_crossers, zap_reads_the_body, zap_tells_the_player, floor_end_shock, floor_end_shocks_crossers, fallen_wire_shock, fallen_wire_shocks_crossers, shock_switch_plain, live_wire_lights_fuel, live_wire_electrifies_liquid, electrified_liquid_shown_and_cut, liquid_conducts_by_its_nature | No raid staged; all shock-floor (live sparks/zaps with battery drain across looks, dead floor harmless when switch open), body-zap (human knockout+knockback+burn, weak-heart death, elephant stagger+burn without knockout, mechanoid EMP stun without knockout, player messages naming victim/source/outcome), floor-end shock, fallen-wire shock, fuel ignition, and electrified liquid (fresh water vs Strong sea reach > fresh, fuel None, crackle + inspect readout, clears at once on power cut) rows read PASS with 0 new Player.log errors. | Any row reads FAIL or UNMEASURED, a raid is staged, a dead shock floor zaps, a mechanoid is ignored or knocked out, a very large animal is knocked out, a healthy pawn dies, salt water does not out-reach fresh water, fuel conducts, crackle survives power cut, or any new Player.log error fires. |
| `gravship_and_persistence` | sc_gravship, sc_ship_ground_wire_snaps, sc_launch_warns_snapping_wires, sc_statics_new_game, sc_removal_consequence, sc_save_reload_wire_down | gravship_connectivity, gravship_keeps_connections, ship_to_ground_wire_snaps, launch_names_wires_that_snap, launch_warning_forgets_unlinked_wire, launch_warning_switch_off, game_statics_reset, statics_clear_between_games, uninstall_clean, walk_scavenger_base | All gravship connectivity, ship-to-ground wire snap (ground + ship stumps on launch/landing), launch warning (names snapping ground anchors, omits unlinked, silent when switch off), statics reset across new-game/load, save/reload wire-down persistence, and bridge-tier clean uninstall rows read PASS with 0 new Player.log errors. | Any row reads FAIL or UNMEASURED, gravship flight drops aboard wires or misses ground-wire snap warning, stale static state leaks across load, save/reload alters census or names our C# classes, uninstall fails to load cleanly, or any new Player.log error fires. |
| `flowworks_joint_yard` | sc_true_to_grid, sc_cords_under_items, sc_cord_entry_pump, sc_settings, sc_shock_reach, sc_owner_change, sc_gravship | connectivity_truth, drawing_true_to_grid, cords_draw_under_things, cord_enters_pipe_device_at_corner, pipe_pole_switch, shock_reach_setting, mod_settings, settings_switch_cleanly | All FlowWorks-joint rows on tier gimmesomeslack_flowworks read PASS with 0 new Player.log errors: drawn cords match true grid without phantom lines, floor cords draw beneath batteries/items dry and in pits, cords enter FlowWorks pumps at corners off pipe ports, pipe-pole switch gates pipe spans cleanly, shock reach (All vs OnlyDownedLines vs None) governs floor ends vs dropped cords, and settings flip/restore cleanly. | Any row reads FAIL or UNMEASURED, a cord draws over a battery/item or into a pump pipe port, a phantom cord bridges unlinked nets, a FlowWorks dropped cord is gated by the aerial master switch, or any new Player.log error fires. |
| `ignition_joint_wind_yard` | sc_ignition_wind_sway_live | wires_lean_with_ignition_wind | On joint GimmeSomeSlack+Ignition small list: IgnitionBridge reports WindAvailable=true and IgnitionLawAvailable=true, overhead span leans with Ignition wind bearing A, reverses at bearing A+180, hangs still (0 lean) in calm, and 0 new Player.log errors fire. | Reflection lookup fails or throws, span ignores Ignition wind bearing or keeps fixed one-sided lean, span moves during calm, or any new Player.log error fires. |

## Matrix

| bar | decided by |
|---|---|
| invisible_conduit | workshop_floor_and_looks |
| cord_slack_lay | workshop_floor_and_looks |
| junction_strips | workshop_floor_and_looks |
| connectivity_truth | flowworks_joint_yard |
| break_ends_live_dead | workshop_floor_and_looks |
| rebuild_cost | workshop_floor_and_looks |
| overhead_spans | aerial_yard_and_wire_jobs |
| downed_spans | aerial_yard_and_wire_jobs |
| fallen_wire_shock | shock_and_liquid_yard |
| wire_down_alert | aerial_yard_and_wire_jobs |
| restring_job | aerial_yard_and_wire_jobs |
| power_theft | aerial_yard_and_wire_jobs |
| four_styles | workshop_floor_and_looks |
| mod_settings | flowworks_joint_yard |
| pipe_pole_switch | flowworks_joint_yard |
| gravship_connectivity | gravship_and_persistence |
| owner_change_cut | aerial_yard_and_wire_jobs |
| game_statics_reset | gravship_and_persistence |
| uninstall_clean | gravship_and_persistence |
| no_hose | offline: T_NO_HOSE |
| floor_end_shock | shock_and_liquid_yard |
| shock_reach_setting | flowworks_joint_yard |
| cords_draw_under_things | flowworks_joint_yard |
| cords_join_stubs_on_position_and_slope | workshop_floor_and_looks |
| switch_off_cords_stay_connected | workshop_floor_and_looks |
| pole_buttons_show_icons | aerial_yard_and_wire_jobs |
| poles_draw_in_front_when_south | aerial_yard_and_wire_jobs |
| no_roof_over_pole | aerial_yard_and_wire_jobs |
| switch_light_reads_state | workshop_floor_and_looks |
| restyle_whole_line | workshop_floor_and_looks |
| look_menu_icons | workshop_floor_and_looks |
| wall_lamp_takes_looks | workshop_floor_and_looks |
| battery_takes_looks | workshop_floor_and_looks |
| ship_to_ground_wire_snaps | gravship_and_persistence |
| launch_names_wires_that_snap | gravship_and_persistence |
| launch_warning_forgets_unlinked_wire | gravship_and_persistence |
| launch_warning_switch_off | gravship_and_persistence |
| fallen_wire_curves_onto_ground | aerial_yard_and_wire_jobs |
| shock_switch_plain | shock_and_liquid_yard |
| every_switch_off_vanilla_power | workshop_floor_and_looks |
| cord_enters_pipe_device_at_corner | flowworks_joint_yard |
| rejoined_cut_wire_leaves_ground | aerial_yard_and_wire_jobs |
| retract_broken_wires_job | aerial_yard_and_wire_jobs |
| link_is_colonist_job | aerial_yard_and_wire_jobs |
| unlink_is_colonist_job | aerial_yard_and_wire_jobs |
| shock_floor_laid_like_floor | shock_and_liquid_yard |
| shock_floor_zaps_crossers | shock_and_liquid_yard |
| zap_reads_the_body | shock_and_liquid_yard |
| zap_tells_the_player | shock_and_liquid_yard |
| live_wire_electrifies_liquid | shock_and_liquid_yard |
| electrified_liquid_shown_and_cut | shock_and_liquid_yard |
| liquid_conducts_by_its_nature | shock_and_liquid_yard |
| wires_lean_with_ignition_wind | ignition_joint_wind_yard |
| new_switches_plain_default_on | workshop_floor_and_looks |
| conduit_invisible | workshop_floor_and_looks |
| cords_lie_slack | workshop_floor_and_looks |
| no_unforced_sharp_turn | workshop_floor_and_looks |
| cords_meet_walls_at_face | workshop_floor_and_looks |
| strip_at_every_junction | workshop_floor_and_looks |
| dense_block_tangle | workshop_floor_and_looks |
| cord_shape_variation_probe | workshop_floor_and_looks |
| cords_never_repeat | workshop_floor_and_looks |
| drawing_true_to_grid | flowworks_joint_yard |
| cut_live_and_dead_ends | workshop_floor_and_looks |
| floor_end_shocks_crossers | shock_and_liquid_yard |
| no_stall_on_rewire | workshop_floor_and_looks |
| spans_above_everything | aerial_yard_and_wire_jobs |
| fallen_span_on_ground | aerial_yard_and_wire_jobs |
| fallen_wire_shocks_crossers | shock_and_liquid_yard |
| restring_cut_span | aerial_yard_and_wire_jobs |
| live_wire_lights_fuel | shock_and_liquid_yard |
| tap_steals_and_costs_goodwill | aerial_yard_and_wire_jobs |
| four_looks_one_run | workshop_floor_and_looks |
| settings_switch_cleanly | flowworks_joint_yard |
| gravship_keeps_connections | gravship_and_persistence |
| owner_change_coils_wires | aerial_yard_and_wire_jobs |
| statics_clear_between_games | gravship_and_persistence |
| no_hose_in_gss | offline: T_NO_HOSE |
| walk_scavenger_base | gravship_and_persistence |
