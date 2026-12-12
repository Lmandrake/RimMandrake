# LeaningScrub 0.1.0 test table (read view of test_table.json)

Made by `pilot_throwaway/make_test_table.py`, 2026-12-12T13:54:57Z. A bar passes when every deciding test passes. Every bar-to-test pair is read from the locked files (coverage_verdict.json checklist parts; scenes.json requirement, exercises, coverage_rest, showcases); none is hand-written.

## Counts

- bars: 123 (locked: 123)
- tests: 117 (33 built offline, 83 scene tests, 1 look)
- scene entries present: 81, absent (Stage 3 work): 2
- built offline green today: 33, red: 0
- bars with every decider runnable today: 123
- bars with no deciding test: 0

## Bars

| bar | scope | proves at | decides | supports | held | runnable today |
|---|---|---|---|---|---|---|
| biome_cast | not_opened | 6 | sc_native_cast | T_SELFTEST, LOOK_STAGE8 | 26 | yes |
| weather_calendar | not_opened | 6 | sc_wind_plain | sc_gale_drawing, sc_wind_audio, sc_gale_exposure, sc_scent, T_SELFTEST | - | yes |
| wind_sound | not_opened | 6 | sc_wind_audio | sc_wind_plain, sc_gale_drawing, sc_gale_exposure, sc_scent, T_WIND_WITNESS_CHECKS | - | yes |
| lean_heading | not_opened | 6 | sc_wind_plain | sc_gale_drawing, sc_wind_audio, sc_gale_exposure, sc_scent, T_SELFTEST | - | yes |
| plant_lean | not_opened | 6 | sc_wind_plain | sc_gale_drawing, sc_wind_audio, sc_gale_exposure, sc_scent, T_SELFTEST | - | yes |
| gale_dust | not_opened | 6 | sc_gale_drawing | sc_wind_plain, sc_wind_audio, sc_gale_exposure, sc_scent | - | yes |
| stall_freeze | not_opened | 6 | sc_stall_wait | sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_STALL_FORMS_CHECKS | - | yes |
| gale_exposure | live_minimal | 6 | sc_gale_exposure | sc_wind_plain, sc_gale_drawing, sc_wind_audio, sc_scent, T_SELFTEST | - | yes |
| gale_turbines | not_opened | 6 | sc_working_wind | sc_home_routes, sc_ordered_travel, ix_route_growth, T_SELFTEST | - | yes |
| gale_raid_weight | not_opened | 6 | sc_raid_weight | T_SELFTEST | - | yes |
| upwind_scent | not_opened | 6 | sc_scent | sc_wind_plain, sc_gale_drawing, sc_wind_audio, sc_gale_exposure, T_STAGE3_BATCH | - | yes |
| downwind_fire | not_opened | 6 | sc_fire_bias, ix_fire_accountability | sc_stamping, sc_maker | - | yes |
| ripple | not_opened | 6 | sc_concealment | sc_stall_wait, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_ECOLOGY_CHECKS, T_STALL_FORMS_CHECKS, T_SELFTEST, T_FAUNA_BEHAVIOURS | - | yes |
| windbreak_lee | not_opened | 6 | sc_lee_reveal | sc_stall_wait, sc_concealment, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places | - | yes |
| stall_hunter | not_opened | 6 | sc_stall_predation, ix_conceal_hunt | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_STALL_FORMS_CHECKS, T_SELFTEST | - | yes |
| vine_islands | not_opened | 6 | sc_island_land | sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SELFTEST | - | yes |
| vine_creep | not_opened | 6 | sc_creep, ix_route_growth | sc_working_wind, sc_home_routes, sc_ordered_travel | - | yes |
| vine_growth_exemption | not_opened | 6 | sc_creep | - | - | yes |
| vine_hazard | not_opened | 6 | sc_vine_contact | sc_island_land, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_VINES_CHECKS | - | yes |
| dripping_harvest | not_opened | 6 | sc_dripping | sc_island_land, sc_vine_contact, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SCENE_RECOVERY, T_SELFTEST | - | yes |
| twitcher | live_minimal | 6 | sc_twitcher, floor_visual | sc_island_land, sc_vine_contact, sc_dripping, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_COLONY_WALK_DRIVER, T_THORNS_CHECKS, T_SELFTEST | - | yes |
| hollow_passage | not_opened | 6 | sc_hollow | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SELFTEST | - | yes |
| crown_mob | not_opened | 6 | sc_crown | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure | - | yes |
| rearing | live_minimal | 6 | sc_rearing, floor_visual | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SELFTEST | - | yes |
| walking | live_minimal | 6 | sc_walking, ix_route_growth | sc_working_wind, sc_home_routes, sc_ordered_travel, T_VINES_CHECKS, T_SELFTEST, T_FUZZ | - | yes |
| hoard | live_minimal | 6 | sc_hoard | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SELFTEST, T_GPT_FIXES, T_FUZZ | - | yes |
| quench | live_minimal | 6 | sc_quench, floor_visual | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SELFTEST, T_FUZZ | - | yes |
| sworn | live_minimal | 6 | sc_sworn | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SIX_CHECKS, T_GPT_FIXES | - | yes |
| shedding | live_minimal | 6 | sc_shedding | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_EDGE_CHECKS | - | yes |
| strangler | live_minimal | 6 | sc_strangler | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_weeper, sc_sleeper, sc_lure, T_ECOLOGY_CHECKS | - | yes |
| weeper | live_minimal | 6 | sc_weeper | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_sleeper, sc_lure, T_VINES_CHECKS | - | yes |
| sleeper | live_minimal | 6 | sc_sleeper, floor_visual | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_lure, T_STALL_FORMS_CHECKS, T_SELFTEST | - | yes |
| lure | live_minimal | 6 | sc_lure | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, T_SELFTEST | - | yes |
| smother_craft | not_opened | 6 | sc_smother_claim, sc_cane_fuel | sc_tree_landmark, sc_tree_shed, sc_tree_scratch, sc_tree_healing, sc_tree_bank, sc_felt_comfort, sc_tree_traces, ix_materials, T_STALL_FORMS_CHECKS | - | yes |
| dead_cane_fuel | not_opened | 6 | sc_cane_fuel | sc_tree_landmark, sc_tree_shed, sc_tree_scratch, sc_tree_healing, sc_tree_bank, sc_felt_comfort, sc_tree_traces, sc_smother_claim, ix_materials | - | yes |
| sweetline_landmark | not_opened | 6 | sc_tree_landmark | sc_tree_shed, sc_tree_scratch, sc_tree_healing, sc_tree_bank, sc_felt_comfort, sc_tree_traces, sc_smother_claim, sc_cane_fuel, ix_materials, T_ECOLOGY_CHECKS | - | yes |
| sweetline_canopy | not_opened | 6 | sc_tree_landmark | sc_tree_shed, sc_tree_scratch, sc_tree_healing, sc_tree_bank, sc_felt_comfort, sc_tree_traces, sc_smother_claim, sc_cane_fuel, ix_materials, T_ECOLOGY_CHECKS | - | yes |
| sweetline_shed | not_opened | 6 | sc_tree_shed | sc_tree_landmark, sc_tree_scratch, sc_tree_healing, sc_tree_bank, sc_felt_comfort, sc_tree_traces, sc_smother_claim, sc_cane_fuel, ix_materials, T_SIX_CHECKS | - | yes |
| sweetline_scratching | not_opened | 6 | sc_tree_scratch | sc_tree_landmark, sc_tree_shed, sc_tree_healing, sc_tree_bank, sc_felt_comfort, sc_tree_traces, sc_smother_claim, sc_cane_fuel, ix_materials, T_SIX_CHECKS | - | yes |
| sweetline_felt_bank | not_opened | 6 | sc_tree_bank | sc_tree_landmark, sc_tree_shed, sc_tree_scratch, sc_tree_healing, sc_felt_comfort, sc_tree_traces, sc_smother_claim, sc_cane_fuel, ix_materials, T_ECOLOGY_CHECKS | - | yes |
| felt_comfort | live_minimal | 6 | sc_felt_comfort | sc_tree_landmark, sc_tree_shed, sc_tree_scratch, sc_tree_healing, sc_tree_bank, sc_tree_traces, sc_smother_claim, sc_cane_fuel, ix_materials | - | yes |
| sweetline_visits | not_opened | 6 | sc_tree_traces | sc_tree_landmark, sc_tree_shed, sc_tree_scratch, sc_tree_healing, sc_tree_bank, sc_felt_comfort, sc_smother_claim, sc_cane_fuel, ix_materials, T_SIX_CHECKS | - | yes |
| runway_bloom | not_opened | 6 | sc_bloom | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places | - | yes |
| vissler_arm_food | not_opened | 6 | sc_arm_food | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places | - | yes |
| thornhold_quills | not_opened | 6 | sc_thornhold_quill | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_THORNS_CHECKS | - | yes |
| thornhold_den_stand | not_opened | 6 | sc_thornhold_den | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_THORNS_CHECKS | - | yes |
| surrik_crustswim | not_opened | 6 | sc_surrik | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_ECOLOGY_CHECKS | - | yes |
| ribbonwhip_wind_concealment | not_opened | 6 | sc_concealment, sc_bloom | sc_stall_wait, sc_lee_reveal, sc_stall_predation, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places | - | yes |
| shirrel_glide | not_opened | 6 | sc_shirrel_flight | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_rollbug, ix_ecology_places, T_EDGE_CHECKS | - | yes |
| shirrel_flight_art | not_opened | 6 | sc_shirrel_flight | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_rollbug, ix_ecology_places, T_EDGE_CHECKS | - | yes |
| rollbug_carrion | not_opened | 6 | sc_rollbug | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, ix_ecology_places, T_STAGE3_BATCH | - | yes |
| ruin_injections | later | 6 | sc_ruins | T_STAGE3_BATCH | - | yes |
| wind_vaporator | later | 6 | sc_vaporator | T_WIND_WITNESS_CHECKS | - | yes |
| scavenger_camps | later | 6 | sc_camps | T_STAGE3_BATCH | - | yes |
| fire_stamping | not_opened | 6 | sc_stamping, ix_fire_accountability | sc_fire_bias, sc_maker | - | yes |
| calling_pyre | later | 6 | sc_pyre_beliefs, sc_pyre_ritual | - | - | yes |
| save_aliases | out | 6 | sc_removed_save_preservation | T_REMOVALS | - | yes |
| acoustic_payload | live_minimal | 6 | sc_acoustic_payload | - | - | yes |
| proximity_hatch | live_minimal | 6 | sc_proximity_hatch | T_SELFTEST | - | yes |
| settings | not_opened | 6 | sc_settings | T_RUNTIME_OBSERVER_COLLECTION, T_SCENE_RECOVERY, T_SELFTEST, T_FAUNA_BEHAVIOURS, T_SHIRREL_GLIDE, T_WILDLIFE_ZERO_PATHS | - | yes |
| dependable_home_routes | approved | 6 | sc_home_routes, ix_route_growth | sc_working_wind, sc_ordered_travel | - | yes |
| ordered_crossing_policy | approved | 6 | sc_ordered_travel, ix_route_growth | sc_working_wind, sc_home_routes | - | yes |
| fire_maker_witness_trail | approved | 6 | sc_maker, ix_fire_accountability | sc_fire_bias, sc_stamping, T_SELFTEST | - | yes |
| premium_dead_cane | approved | 6 | sc_cane_fuel | sc_tree_landmark, sc_tree_shed, sc_tree_scratch, sc_tree_healing, sc_tree_bank, sc_felt_comfort, sc_tree_traces, sc_smother_claim, ix_materials | - | yes |
| shokka_ambush | approved | 6 | sc_shokka | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_EDGE_CHECKS | - | yes |
| fuzzviper_ambush | approved | 6 | sc_fuzzviper | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places | - | yes |
| ribbonwhip_canopy_route | approved | 6 | sc_ribbon_route | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places | - | yes |
| pillowmoss_wet_spot | approved | 6 | sc_pillowmoss | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_SELFTEST | - | yes |
| tanglefuzz_den_ecology | approved | 6 | sc_tanglefuzz | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_SIX_CHECKS | - | yes |
| cruststar_grazing_ecology | approved | 6 | sc_cruststar | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_shirrel_flight, sc_rollbug, ix_ecology_places | - | yes |
| vissler_finite_arm_regrowth | approved | 6 | sc_arm_regrowth | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places | - | yes |
| bark_wardens_removed | out | 6 | sc_cuts | - | - | yes |
| farmer_camps_removed | out | 6 | sc_cuts | - | - | yes |
| sweetline_scratching_healing | approved | 6 | sc_tree_healing | sc_tree_landmark, sc_tree_shed, sc_tree_scratch, sc_tree_bank, sc_felt_comfort, sc_tree_traces, sc_smother_claim, sc_cane_fuel, ix_materials, T_SIX_CHECKS | - | yes |
| route_observer | offline | 4-5 | sc_route_observer | T_STAGE3_BATCH | - | yes |
| witness_observer | offline | 4-5 | sc_witness_observer | T_WIND_WITNESS_CHECKS | - | yes |
| economy_observer | offline | 4-5 | sc_economy_observer | sc_economy_production_observer | - | yes |
| wind_plain | live_minimal | 6 | sc_wind_plain, floor_visual | T_SELFTEST | - | yes |
| gale_drawing | live_minimal | 6 | sc_gale_drawing, floor_visual | T_SELFTEST | - | yes |
| wind_audio | live_minimal | 6 | sc_wind_audio | T_WIND_WITNESS_CHECKS | - | yes |
| working_wind | live_minimal | 6 | sc_working_wind | T_SELFTEST | - | yes |
| raid_weight | quicktest | 6 | sc_raid_weight | T_SELFTEST | - | yes |
| scent | live_minimal | 6 | sc_scent | T_FUZZ, T_STAGE3_BATCH | - | yes |
| fire_bias | live_minimal | 6 | sc_fire_bias | - | - | yes |
| stall_wait | live_minimal | 6 | sc_stall_wait | T_STALL_FORMS_CHECKS, T_SELFTEST | - | yes |
| concealment | live_minimal | 6 | sc_concealment | - | - | yes |
| lee_reveal | live_minimal | 6 | sc_lee_reveal | T_SELFTEST | - | yes |
| stall_predation | live_minimal | 6 | sc_stall_predation | T_STALL_FORMS_CHECKS, T_SELFTEST | - | yes |
| island_land | live_minimal | 6 | sc_island_land | T_SELFTEST | - | yes |
| creep | live_minimal | 6 | sc_creep | T_SELFTEST | - | yes |
| home_routes | live_minimal | 6 | sc_home_routes | - | - | yes |
| ordered_travel | live_minimal | 6 | sc_ordered_travel | T_SELFTEST | - | yes |
| vine_contact | live_minimal | 6 | sc_vine_contact | T_VINES_CHECKS | - | yes |
| dripping | live_minimal | 6 | sc_dripping | T_SCENE_RECOVERY, T_SELFTEST, T_SITE | - | yes |
| hollow | live_minimal | 6 | sc_hollow | T_SELFTEST | - | yes |
| crown | live_minimal | 6 | sc_crown | T_SELFTEST, T_GPT_FIXES | - | yes |
| smother_claim | live_minimal | 6 | sc_smother_claim | T_PROOF_CLOCK, T_STALL_FORMS_CHECKS, T_SELFTEST | - | yes |
| cane_fuel | live_minimal | 6 | sc_cane_fuel | - | - | yes |
| tree_landmark | live_minimal | 6 | sc_tree_landmark, floor_visual | T_ECOLOGY_CHECKS, T_SELFTEST | - | yes |
| tree_shed | live_minimal | 6 | sc_tree_shed | T_SIX_CHECKS | - | yes |
| tree_scratch | live_minimal | 6 | sc_tree_scratch | T_SIX_CHECKS | - | yes |
| tree_healing | live_minimal | 6 | sc_tree_healing | T_SIX_CHECKS | - | yes |
| tree_bank | live_minimal | 6 | sc_tree_bank | T_ECOLOGY_CHECKS | - | yes |
| tree_traces | live_minimal | 6 | sc_tree_traces | T_SIX_CHECKS | - | yes |
| native_cast | live_minimal | 6 | sc_native_cast, floor_payload | T_SELFTEST | - | yes |
| bloom | live_minimal | 6 | sc_bloom | T_ECOLOGY_KERNEL, T_ECOLOGY_CHECKS, T_SELFTEST, T_FAUNA_BEHAVIOURS, T_FUZZ | - | yes |
| arm_regrowth | live_minimal | 6 | sc_arm_regrowth | - | - | yes |
| arm_food | live_minimal | 6 | sc_arm_food | - | - | yes |
| thornhold_quill | live_minimal | 6 | sc_thornhold_quill | T_THORNS_CHECKS | - | yes |
| thornhold_den | live_minimal | 6 | sc_thornhold_den | T_THORNS_CHECKS | - | yes |
| surrik | live_minimal | 6 | sc_surrik | T_ECOLOGY_CHECKS, T_FAUNA_BEHAVIOURS | - | yes |
| shokka | live_minimal | 6 | sc_shokka | T_EDGE_CHECKS | - | yes |
| fuzzviper | live_minimal | 6 | sc_fuzzviper | - | - | yes |
| ribbon_route | live_minimal | 6 | sc_ribbon_route | T_SELFTEST | - | yes |
| pillowmoss | live_minimal | 6 | sc_pillowmoss | T_SELFTEST | - | yes |
| tanglefuzz | live_minimal | 6 | sc_tanglefuzz | T_SIX_CHECKS | - | yes |
| cruststar | live_minimal | 6 | sc_cruststar | T_SELFTEST | - | yes |
| shirrel_flight | live_minimal | 6 | sc_shirrel_flight | T_EDGE_CHECKS | - | yes |
| rollbug | live_minimal | 6 | sc_rollbug | T_SELFTEST, T_FAUNA_BEHAVIOURS, T_STAGE3_BATCH | - | yes |
| stamping | live_minimal | 6 | sc_stamping | - | - | yes |
| maker | live_minimal | 6 | sc_maker | T_RUNTIME_OBSERVER_COLLECTION, T_WIND_WITNESS_CHECKS, T_THORNS_CHECKS, T_SIX_CHECKS, T_EDGE_CHECKS, T_SELFTEST | - | yes |
| cuts | live_minimal | 6 | sc_cuts, sc_removed_save_preservation, floor_payload, floor_recovery | T_REMOVALS | - | yes |
| colony_walk | live_minimal | 6 | sc_colony_walk, floor_runtime, sc_settings, floor_persistence | T_COLONY_WALK_DRIVER, T_SELFTEST | - | yes |

## Tests

| test | kind | stage | file::entry | today | item |
|---|---|---|---|---|---|
| T_COLONY_WALK_DRIVER | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_colony_walk.py | PASS | - |
| T_PROOF_CLOCK | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_smother_proof_clock.py | PASS | - |
| T_ECONOMY_CAPTURE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_economy_capture.py | PASS | - |
| T_ECONOMY_CHRONOLOGY | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_economy_chronology.py | PASS | - |
| T_RUNTIME_OBSERVER_COLLECTION | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_runtime_observer_collection.py | PASS | - |
| T_SCENE_LOG_GUARD | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_scene_log_guard.py | PASS | - |
| T_SCENE_RECOVERY | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_scene_recovery.py | PASS | - |
| T_THUNDERSTEP_BASE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_thunderstep_base.py | PASS | - |
| T_ROUTE_RUNTIME | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_route_permission_runtime.py | PASS | - |
| T_WITNESS_RUNTIME | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_witness_runtime.py | PASS | - |
| T_ECOLOGY_KERNEL | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_scrub_ecology_kernel.py | PASS | - |
| T_REMOVALS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_stage3_removals.py | PASS | - |
| T_HEALING_KERNEL | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_healing_kernel.py | PASS | - |
| T_ECONOMICS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_economics.py | PASS | - |
| T_WIND_WITNESS_CHECKS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_wind_witness_checks.py | PASS | - |
| T_VINES_CHECKS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_vines_checks.py | PASS | - |
| T_THORNS_CHECKS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_thorns_checks.py | PASS | - |
| T_SIX_CHECKS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_six_checks.py | PASS | - |
| T_ECOLOGY_CHECKS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_ecology_checks.py | PASS | - |
| T_STALL_FORMS_CHECKS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_stall_forms_checks.py | PASS | - |
| T_EDGE_CHECKS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_edge_checks.py | PASS | - |
| T_SELFTEST | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_leaningscrub.py | PASS | - |
| T_FAUNA_BEHAVIOURS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_leaningscrub_fauna_behaviours.py | PASS | - |
| T_GPT_FIXES | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_leaningscrub_gpt_fixes.py | PASS | - |
| T_SHIRREL_GLIDE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_leaningscrub_shirrel_glide.py | PASS | - |
| T_SITE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_leaningscrub_site.py | PASS | - |
| T_SOUNDSCAPE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_scrub_soundscape.py | PASS | - |
| T_WILDLIFE_ZERO_PATHS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_scrub_wildlife_zero_paths.py | PASS | - |
| T_WIND | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_scrub_wind.py | PASS | - |
| T_SHED_PROBE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_sweetline_shed_probe.py | PASS | - |
| T_FUZZ | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_leaningscrub_fuzz.py | PASS | - |
| T_LINT_DEFS | offline | 4-5 | src/RimMandrake/LeaningScrub/lint_leaningscrub_defs.py | PASS | - |
| T_STAGE3_BATCH | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_stage3_batch.py | PASS | - |
| look_existing_home | live_minimal | 6 | src/RimMandrake/LeaningScrub/northstar/venomvine_islands_live.py::stage | entry present | SCRUB_PROVE_ROUTES_AND_SAVED_JOURNEY |
| sc_wind_plain | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_wind_plain | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_gale_drawing | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_gale_drawing | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_wind_audio | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_wind_witness.py::scene_wind_audio | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_working_wind | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_working_wind | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_gale_exposure | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_gale_exposure | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_raid_weight | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_raid_weight | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_scent | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_scent | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_fire_bias | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_fire_bias | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_stall_wait | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_stall_wait | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_concealment | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_concealment | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_lee_reveal | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_lee_reveal | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_stall_predation | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_stall_predation | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_island_land | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_island_land | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_creep | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_creep | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_home_routes | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_home_routes | entry present | SCRUB_PROVE_ROUTES_AND_SAVED_JOURNEY |
| sc_ordered_travel | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_ordered_travel | entry present | SCRUB_PROVE_ROUTES_AND_SAVED_JOURNEY |
| sc_vine_contact | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_vines.py::scene_vine_contact | entry present | RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_NINE_BARS_LEFT |
| sc_dripping | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_dripping | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_twitcher | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_thorns.py::scene_twitcher | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_hollow | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_hollow | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_crown | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_crown | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_rearing | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_rearing | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_walking | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_vines.py::scene_walking | entry present | RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_NINE_BARS_LEFT |
| sc_hoard | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_hoard | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_quench | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_quench | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_sworn | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_six.py::scene_sworn | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_shedding | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_edges.py::scene_shedding | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_strangler | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_ecology.py::scene_strangler | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_weeper | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_vines.py::scene_weeper | entry present | RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_NINE_BARS_LEFT |
| sc_sleeper | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_sleeper | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_lure | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_lure | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_smother_claim | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_smother_claim | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_cane_fuel | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_cane_fuel | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_tree_landmark | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_ecology.py::scene_tree_landmark | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_tree_shed | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_six.py::scene_tree_shed | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_tree_scratch | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_six.py::scene_tree_scratch | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_tree_healing | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_six.py::scene_tree_healing | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_tree_bank | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_ecology.py::scene_tree_bank | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_felt_comfort | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_felt_comfort | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_tree_traces | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_six.py::scene_tree_traces | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_native_cast | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_native_cast | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_bloom | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_bloom | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_arm_regrowth | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_arm_regrowth | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_arm_food | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_arm_food | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_thornhold_quill | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_thorns.py::scene_thornhold_quill | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_thornhold_den | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_thorns.py::scene_thornhold_den | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_surrik | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_ecology.py::scene_surrik | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_shokka | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_edges.py::scene_shokka | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_fuzzviper | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_fuzzviper | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_ribbon_route | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_ribbon_route | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_pillowmoss | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_pillowmoss | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_tanglefuzz | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_six.py::scene_tanglefuzz | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_cruststar | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_cruststar | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_shirrel_flight | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_edges.py::scene_shirrel_flight | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_rollbug | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_rollbug | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_ruins | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_ruins | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_vaporator | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_wind_witness.py::scene_vaporator | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_camps | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_camps | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_stamping | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_stamping | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_maker | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_maker | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_pyre_beliefs | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_pyre_beliefs | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_pyre_ritual | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_pyre_ritual | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_settings | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_settings | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_cuts | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_cuts | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_route_observer | offline | 4-5 | src/RimMandrake/LeaningScrub/validation.py::scene_route_observer | PASS | SCRUB_PROVE_ROUTES_AND_SAVED_JOURNEY |
| sc_witness_observer | offline | 4-5 | src/RimMandrake/LeaningScrub/validation_wind_witness.py::scene_witness_observer | PASS | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_economy_observer | offline | 4-5 | src/RimMandrake/LeaningScrub/validation.py::scene_economy_observer | PASS | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_colony_walk | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_colony_walk | entry present | SCRUB_PROVE_ROUTES_AND_SAVED_JOURNEY |
| sc_removed_save_preservation | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_removed_save_preservation | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_acoustic_payload | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_acoustic_payload | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_proximity_hatch | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_proximity_hatch | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| ix_route_growth | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_ix_route_growth | entry present | SCRUB_PROVE_ROUTES_AND_SAVED_JOURNEY |
| ix_conceal_hunt | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_ix_conceal_hunt | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| ix_materials | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_ix_materials | entry absent | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| ix_fire_accountability | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_ix_fire_accountability | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| ix_ecology_places | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_ix_ecology_places | entry absent | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| floor_runtime | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_floor_runtime | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| floor_persistence | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_floor_persistence | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| floor_payload | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_floor_payload | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| floor_visual | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_floor_visual | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| floor_recovery | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation.py::scene_floor_recovery | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_economy_production_observer | live_minimal | 6 | src/RimMandrake/LeaningScrub/validation_economy_capture.py::scene_economy_production_observer | entry present | RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT |
| LOOK_STAGE8 | look | 8 | - | Stage 8: the owner's own walk | - |

## Held statements placed

| source row | bars | tests | note |
|---|---|---|---|
| design/RimMandrake/validation_holding/owner_look_defects_2026-11-12.md row 26 | biome_cast | sc_native_cast, LOOK_STAGE8 | a question, not a defect: the dinosaur he saw in big pit BP3 is RM_Segnosaurus, LeaningScrub's absorbed fauna (RM_Absorbed_Segnosaurus.xml); the pit-site wildlife clear landed a09040a09e; the cast's presence and natural generation are what sc_native_cast decides, and he judges whether it belongs at the walk |
