# Live plan: WreckedMachines 0.1.0

The smallest set of dense scenarios that decides every locked bar, written after the build and the offline tests are complete and before any live test (`CLAUDE.md` §The test is built with the item; the live tests come last). One scenario stages one place where many bars act at the same time. Write each PASS and FAIL reading before the run.

Written 2026-12-05 by the BENCH helper of `RIMMANDRAKE_PREPARE_WRECKEDMACHINES_BY_HAND_BEFORE_IT_ADVANCES`, before the builder's Stage 3 run. The build is not complete: `mod_built.py check WreckedMachines` reads NOT BUILT on 10 rows of `build_state.md` (the placement of wrecks in the world, the old save scene and others). So this page is the plan for the live pass after that build. It does not open the live card early: `report_cards.py live-gate` also waits for the Offline build and Blind challenge cards.

Ported to the quiet range on 2026-12-11 (`RIMMANDRAKE_PORT_WRECKEDMACHINES_SCENES_ONTO_QUIET_RANGE`): 3 scenarios before, 6 after; the 27 live runs are unchanged. Each scenario is one bay of `range.json`; each run is a modcheck chain of `validation.py` split at its `START_MARK` by `src/RimMandrake/Utils/scene_modcheck.py` (adapter `src/RimMandrake/WreckedMachines/range_scenes.py`). The runs that generate world maps moved to `wrecks_in_the_world`; the runs whose start loads a save that the range does not make moved to `from_saves_of_play`; the run that needs a list without Research Reinvented (`sc_study_without_research_reinvented`) stays in `smelter_comes_home`: the range loads `wreckedmachines_solo`, so its modcheck chain reads it on its own tier `wreckedmachines_no_research_reinvented`, and the bay's readings of its bars come from the scene's other runs. `sc_cannery_tier` reads on the range's `wreckedmachines_solo` list, which holds Vanilla Cooking Expanded (a superset of its tier `wreckedmachines_cannery`).


No scenario stages a raid. `sc_old_save` decides no bar (floor line `save_compat`). It runs in `from_saves_of_play` because the live gate refuses a check that is in no scenario. Its entry point `scene_old_save` loads the save `RM_WM_OLD_SAVE_BEFORE_THE_MOD`, which the chain `make_old_save` writes first on the tier `wreckedmachines_old_save_maker` (the small list without this mod; `test_table.json`, `sc_old_save.maker`).

version: 0.1.0

## Scenarios

| scenario | runs | bars | PASS reads | FAIL reads |
|---|---|---|---|---|
| smelter_comes_home | sc_no_handouts, sc_carry_wreck_home, sc_study_opens_first_project, sc_second_study, sc_repair_on_machine, sc_repair_cancelled, sc_uninstall_during_repair, sc_repair_needs_ground, sc_component_gate, sc_study_without_research_reinvented | inv_ancient_component, inv_ancient_component_source, inv_emanator_line, inv_grade_changed_signal, inv_grade_ladder, inv_power_cell_line, inv_study_the_wreck, last_repair_needs_component, only_by_repair, repair_on_the_machine, study_opens_research, wreck_comes_home | The generator's output holds no working power cell or emanator. A colonist uninstalls the wreck, carries it home and installs it; a wall is refused. Study of the wreck, and only study, opens the first project, then the second. Each repair is done on the machine, needs its ground, keeps the wreck on a cancel, gives a Kludged cell on an uninstall after the repair, and the last repair waits for the component. | A working cell or emanator in the generator's output; a carried wreck with no carried form, or a wall that can be uninstalled; a project that opens with no study or by time; a repair from a bench, or one that completes after a cancel; a last repair that completes with no component. |
| wrecks_in_the_world | sc_ruin_holds_wrecks, sc_rare_wreck_ordinary_map, sc_caravan_wreck_home | inv_ancient_component_source, inv_mod_settings, inv_wreck_found_in_world, last_repair_needs_component, wreck_comes_home, wreck_is_found | Ruin maps that the game generates hold wrecked machines and an Ancient Component in ruin rooms, none outside; with ruin placement off they hold none. Ordinary maps hold a wreck only rarely, among rubble and reachable from the edge. A wreck is packed into a caravan within its capacity. | A wreck or component outside a ruin room, or one that stands with placement off; an ordinary map with several wrecks or a component; an unreachable wreck; a caravan that cannot carry a wreck. |
| ancient_factory_floor | sc_menu_and_research, sc_every_machine_onboarded, sc_levels_do_their_work, sc_levels_under_settings, sc_three_looks_rows, sc_marks_agree, sc_cell_and_emanator, sc_cannery_tier | inv_donor_smelter_hidden, inv_emanator_line, inv_grade_ladder, inv_mod_settings, inv_more_factory_machines, inv_power_cell_line, inv_smelter_line, levels_of_function, levels_told_apart, only_by_repair, repair_on_the_machine, study_opens_research | One quicktest map with every onboarded machine at each level beside the factory mod's own. No level of any machine is in the build menu before or after the research, and the donor smelter is hidden. Each machine offers its study gizmo and its repair order where its row says. A Kludged machine does a part of the donor's work and a Refurbished one all of it, slower than the Original, and the Original's def is unchanged. Settings changes reach the machines and come back field by field. The power cell lights more lamps and the emanator calms more at each level, both below the base game's own. A reader tells the three looks apart in every row, and the marks agree with the text. The cannery behaves as the others on its tier. | A level of any machine in the build menu; the donor smelter buildable; a gizmo or order on a machine whose row says none, or none where the row says one; two levels with the same work, or a Refurbished machine as fast as the Original; a setting that does not reach the machines or does not come back; a cell or emanator that matches or beats the base game's; two looks that the reader cannot tell apart, or a mark that disagrees with its text. |
| switches_off | sc_switch_machine_off, sc_all_switches_off, sc_forge_plasteel | inv_alloy_forge_gates, inv_donor_smelter_hidden, inv_mod_settings, inv_power_cell_line, levels_of_function, switch_gives_machine_back | One game read with each Mod Settings line in turn. A machine whose line is off is the factory mod's own machine again: in the build menu behind its own research, and its wreck absent from the placement list; the untouched smelter reads the same in every pass. With every line off the game loads and plays as the factory mod alone. The alloy forge offers plasteel only when it is Refurbished; with the forge's line off the factory mod's own forge offers plasteel as that mod has it. | A machine with its line off that is still absent from the build menu or whose wreck is still placed; the untouched smelter changed by another machine's line; a game that does not load or errors with every line off; plasteel from a Wrecked or Kludged forge, or no plasteel from the factory mod's own forge with the line off. |
| from_saves_of_play | sc_whole_journey, sc_whole_second_order, sc_old_save | study_opens_research, whole_journey | From a starting save of play, by orders, clock and saves only, the whole journey ends with one machine Refurbished and the other Kludged naming the missing component, in both orders, and the two orders differ only in which machine got the component. An old factory save made before the mod loads with its machines working and a clean log. | Any spawn, research or level command in the journey's call list; end states of the two orders that differ in more than which machine got the component; an old save whose machines vanish or whose log holds an error. |

## Matrix

| bar | decided by |
|---|---|
| inv_grade_ladder | smelter_comes_home, ancient_factory_floor |
| inv_smelter_line | ancient_factory_floor, offline:T_ONBOARDED_SET, offline:T_ONBOARDING_COMPLETE |
| inv_power_cell_line | smelter_comes_home, ancient_factory_floor, switches_off |
| inv_emanator_line | smelter_comes_home, ancient_factory_floor |
| inv_study_the_wreck | smelter_comes_home |
| inv_ancient_component | smelter_comes_home |
| inv_donor_smelter_hidden | ancient_factory_floor, switches_off, offline:T_ONBOARDED_SET, offline:T_ONBOARDING_COMPLETE |
| inv_mod_settings | wrecks_in_the_world, ancient_factory_floor, switches_off |
| inv_wrecks_draw_links | offline:sc_wreck_link_tags |
| inv_alloy_forge_gates | switches_off |
| inv_one_salvage_rule | offline:T_SALVAGE_RULE |
| inv_distillation_module | offline:T_DISTILLATION_LOADS, offline:sc_text_names_no_setting |
| inv_wreck_found_in_world | wrecks_in_the_world |
| inv_ancient_component_source | smelter_comes_home, wrecks_in_the_world |
| inv_wealth_exclusion | offline:T_LATER_STAYS_OUT |
| inv_grade_changed_signal | smelter_comes_home, offline:T_REPAIR_STATE_WALK |
| inv_turret_line | offline:T_LATER_STAYS_OUT |
| inv_more_factory_machines | ancient_factory_floor, offline:T_ONBOARDED_SET, offline:T_ONBOARDING_COMPLETE |
| only_by_repair | smelter_comes_home, ancient_factory_floor |
| wreck_is_found | wrecks_in_the_world |
| wreck_comes_home | smelter_comes_home, wrecks_in_the_world |
| study_opens_research | smelter_comes_home, ancient_factory_floor, from_saves_of_play, offline:T_ONBOARDED_SET, offline:T_ONBOARDING_COMPLETE |
| repair_on_the_machine | smelter_comes_home, ancient_factory_floor, offline:T_ONBOARDED_SET, offline:T_ONBOARDING_COMPLETE |
| levels_of_function | ancient_factory_floor, switches_off, offline:T_ONBOARDED_SET, offline:T_ONBOARDING_COMPLETE |
| last_repair_needs_component | smelter_comes_home, wrecks_in_the_world |
| levels_told_apart | ancient_factory_floor, offline:sc_text_names_no_setting, offline:T_ONBOARDED_SET, offline:T_ONBOARDING_COMPLETE |
| switch_gives_machine_back | switches_off |
| no_setting_named | offline:sc_text_names_no_setting |
| wrecks_join_lines | offline:sc_wreck_link_tags |
| whole_journey | from_saves_of_play |
