# WreckedMachines 0.1.0 walk brief

written_by: program

## What to open

Open save `WRECKEDMACHINES_0.1.0_WALK_REBUILT_20261213_111405`.

Grid key (x, z, width, height)

| mod | station | name | cells (x, z, w, h) |
|---|---|---|---|
| WreckedMachines | 1 | Machine levels: alloyforge to autoloom | 51, 91, 36, 32 |
| WreckedMachines | 2 | Machine levels: biofuelrefinery to distillery | 87, 91, 36, 32 |
| WreckedMachines | 3 | Machine levels: drill to machiningbay | 51, 127, 36, 32 |
| WreckedMachines | 4 | Machine levels: masonrysaw to smelter | 87, 127, 36, 32 |
| WreckedMachines | 5 | A repair in the middle | 139, 94, 13, 13 |
| WreckedMachines | 6 | A study under way | 139, 120, 13, 13 |
| WreckedMachines | 7 | The last repair needs the Ancient Component | 139, 143, 14, 13 |
| WreckedMachines | 8 | Settings and where wrecks are found | 119, 165, 12, 6 |

## What changed since his last look

No changes listed in the version record.

## Known, not fixed: you need not report these

- WreckedMachines 0.1.0 TO HIS EYE: 0.
- Checks without a current passing row: `sc_menu_and_research`, `sc_no_handouts`, `sc_ruin_holds_wrecks`, `sc_rare_wreck_ordinary_map`, `sc_carry_wreck_home`, `sc_study_opens_first_project`, `sc_second_study`, `sc_repair_on_machine`, `sc_repair_cancelled`, `sc_levels_do_their_work`, `sc_levels_under_settings`, `sc_forge_plasteel`, `sc_cell_and_emanator`, `sc_component_gate`, `sc_three_looks_rows`, `sc_marks_agree`, `sc_switch_machine_off`, `sc_all_switches_off`, `sc_whole_journey`, `sc_whole_second_order`, `sc_uninstall_during_repair`, `sc_repair_needs_ground`, `sc_study_without_research_reinvented`, `sc_cannery_tier`, `sc_every_machine_onboarded`, `sc_caravan_wreck_home`.

## What I noticed first

Use the grid key to find the stations in order.

## Bars and deciding checks

- `inv_grade_ladder` — sc_repair_on_machine, sc_levels_under_settings, sc_component_gate
- `inv_smelter_line` — sc_levels_do_their_work, sc_menu_and_research, sc_three_looks_rows, T_ONBOARDED_SET, T_ONBOARDING_COMPLETE
- `inv_power_cell_line` — sc_cell_and_emanator, sc_levels_under_settings, sc_carry_wreck_home, sc_switch_machine_off
- `inv_emanator_line` — sc_cell_and_emanator, sc_marks_agree, sc_carry_wreck_home, sc_no_handouts
- `inv_study_the_wreck` — sc_study_opens_first_project, sc_second_study, sc_study_without_research_reinvented
- `inv_ancient_component` — sc_component_gate
- `inv_donor_smelter_hidden` — sc_menu_and_research, sc_switch_machine_off, sc_every_machine_onboarded, T_ONBOARDED_SET, T_ONBOARDING_COMPLETE
- `inv_mod_settings` — sc_switch_machine_off, sc_all_switches_off, sc_levels_under_settings, sc_ruin_holds_wrecks, sc_cannery_tier
- `inv_wrecks_draw_links` — sc_wreck_link_tags
- `inv_alloy_forge_gates` — sc_forge_plasteel
- `inv_one_salvage_rule` — T_SALVAGE_RULE
- `inv_distillation_module` — T_DISTILLATION_LOADS, sc_text_names_no_setting
- `inv_wreck_found_in_world` — sc_ruin_holds_wrecks, sc_rare_wreck_ordinary_map, sc_caravan_wreck_home
- `inv_ancient_component_source` — sc_ruin_holds_wrecks, sc_no_handouts, sc_rare_wreck_ordinary_map
- `inv_wealth_exclusion` — T_LATER_STAYS_OUT
- `inv_grade_changed_signal` — sc_repair_on_machine, T_REPAIR_STATE_WALK
- `inv_turret_line` — T_LATER_STAYS_OUT
- `inv_more_factory_machines` — sc_menu_and_research, sc_three_looks_rows, sc_cannery_tier, sc_every_machine_onboarded, T_ONBOARDED_SET, T_ONBOARDING_COMPLETE
- `only_by_repair` — sc_menu_and_research, sc_no_handouts, sc_cannery_tier, sc_component_gate
- `wreck_is_found` — sc_ruin_holds_wrecks, sc_rare_wreck_ordinary_map
- `wreck_comes_home` — sc_carry_wreck_home, sc_caravan_wreck_home
- `study_opens_research` — sc_study_opens_first_project, sc_second_study, sc_whole_second_order, sc_study_without_research_reinvented, sc_every_machine_onboarded, T_ONBOARDED_SET, T_ONBOARDING_COMPLETE
- `repair_on_the_machine` — sc_repair_on_machine, sc_repair_cancelled, sc_repair_needs_ground, sc_component_gate, sc_every_machine_onboarded, sc_cannery_tier, T_ONBOARDED_SET, T_ONBOARDING_COMPLETE
- `levels_of_function` — sc_levels_do_their_work, sc_forge_plasteel, sc_cell_and_emanator, sc_levels_under_settings, sc_every_machine_onboarded, sc_cannery_tier, T_ONBOARDED_SET, T_ONBOARDING_COMPLETE
- `last_repair_needs_component` — sc_component_gate, sc_ruin_holds_wrecks, sc_no_handouts
- `levels_told_apart` — sc_three_looks_rows, sc_marks_agree, sc_text_names_no_setting, T_ONBOARDED_SET, T_ONBOARDING_COMPLETE
- `switch_gives_machine_back` — sc_switch_machine_off, sc_all_switches_off, sc_forge_plasteel
- `no_setting_named` — sc_text_names_no_setting
- `wrecks_join_lines` — sc_wreck_link_tags
- `whole_journey` — sc_whole_journey, sc_whole_second_order
