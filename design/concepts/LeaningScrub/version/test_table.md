# LeaningScrub 0.1.0 test table (read view of test_table.json)

Made by `pilot_throwaway/make_test_table.py`, 2026-12-12T21:41:29Z. A bar passes when every deciding test passes. Every bar-to-test pair is read from the locked files (coverage_verdict.json checklist parts; scenes.json requirement, exercises, coverage_rest, showcases); none is hand-written.

## Counts

- bars: 123 (locked: 123)
- tests: 158 (74 built offline, 83 scene tests, 1 look)
- scene entries present: 83, absent (Stage 3 work): 0
- built offline green today: 74, red: 0
- bars with every decider runnable today: 123
- bars with no deciding test: 0

## Bars

| bar | scope | proves at | decides | supports | held | runnable today |
|---|---|---|---|---|---|---|
| biome_cast | not_opened | 6 | sc_native_cast | T_SELFTEST, T_SAVED_RANGE, LOOK_STAGE8 | 26 | yes |
| weather_calendar | not_opened | 6 | sc_wind_plain | sc_gale_drawing, sc_wind_audio, sc_gale_exposure, sc_scent, T_SELFTEST, T_SAVED_RANGE, T_WEATHER_RANGE | - | yes |
| wind_sound | not_opened | 6 | sc_wind_audio | sc_wind_plain, sc_gale_drawing, sc_gale_exposure, sc_scent, T_WIND_WITNESS_CHECKS, T_SAVED_RANGE, T_WEATHER_RANGE | - | yes |
| lean_heading | not_opened | 6 | sc_wind_plain | sc_gale_drawing, sc_wind_audio, sc_gale_exposure, sc_scent, T_SELFTEST, T_WEATHER_RANGE | - | yes |
| plant_lean | not_opened | 6 | sc_wind_plain | sc_gale_drawing, sc_wind_audio, sc_gale_exposure, sc_scent, T_SELFTEST, T_WEATHER_RANGE | - | yes |
| gale_dust | not_opened | 6 | sc_gale_drawing | sc_wind_plain, sc_wind_audio, sc_gale_exposure, sc_scent, T_WEATHER_RANGE | - | yes |
| stall_freeze | not_opened | 6 | sc_stall_wait | sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_STALL_FORMS_CHECKS | - | yes |
| gale_exposure | live_minimal | 6 | sc_gale_exposure | sc_wind_plain, sc_gale_drawing, sc_wind_audio, sc_scent, T_SELFTEST, T_WEATHER_RANGE | - | yes |
| gale_turbines | not_opened | 6 | sc_working_wind | sc_home_routes, sc_ordered_travel, ix_route_growth, T_SELFTEST, T_HOME_SCENE_RANGE | - | yes |
| gale_raid_weight | not_opened | 6 | sc_raid_weight | T_SELFTEST, T_WEATHER_RANGE | - | yes |
| upwind_scent | not_opened | 6 | sc_scent | sc_wind_plain, sc_gale_drawing, sc_wind_audio, sc_gale_exposure, T_STAGE3_BATCH, T_WEATHER_RANGE | - | yes |
| downwind_fire | not_opened | 6 | sc_fire_bias, ix_fire_accountability | sc_stamping, sc_maker, T_SAVED_RANGE | - | yes |
| ripple | not_opened | 6 | sc_concealment | sc_stall_wait, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_ECOLOGY_CHECKS, T_STALL_FORMS_CHECKS, T_SELFTEST, T_FAUNA_BEHAVIOURS, T_SAVED_RANGE, T_RIPPLE_RANGE, T_RIPPLE_TARGETING, T_RIPPLE_NATIVE_API, T_STALL_FORMS_PRODUCER | - | yes |
| windbreak_lee | not_opened | 6 | sc_lee_reveal | sc_stall_wait, sc_concealment, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places | - | yes |
| stall_hunter | not_opened | 6 | sc_stall_predation, ix_conceal_hunt | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_STALL_FORMS_CHECKS, T_SELFTEST, T_STALL_FORMS_PRODUCER | - | yes |
| vine_islands | not_opened | 6 | sc_island_land | sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SELFTEST, T_HOME_SCENE_RANGE | - | yes |
| vine_creep | not_opened | 6 | sc_creep, ix_route_growth | sc_working_wind, sc_home_routes, sc_ordered_travel, T_HOME_SCENE_RANGE | - | yes |
| vine_growth_exemption | not_opened | 6 | sc_creep | T_HOME_SCENE_RANGE | - | yes |
| vine_hazard | not_opened | 6 | sc_vine_contact | sc_island_land, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_VINES_CHECKS | - | yes |
| dripping_harvest | not_opened | 6 | sc_dripping | sc_island_land, sc_vine_contact, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SCENE_RECOVERY, T_SELFTEST | - | yes |
| twitcher | live_minimal | 6 | sc_twitcher, floor_visual | sc_island_land, sc_vine_contact, sc_dripping, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_COLONY_WALK_DRIVER, T_THORNS_CHECKS, T_SELFTEST | - | yes |
| hollow_passage | not_opened | 6 | sc_hollow | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SELFTEST | - | yes |
| crown_mob | not_opened | 6 | sc_crown | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure | - | yes |
| rearing | live_minimal | 6 | sc_rearing, floor_visual | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_FORMS_TIMING, T_SELFTEST, T_VINE_ROOMS_RANGE | - | yes |
| walking | live_minimal | 6 | sc_walking, ix_route_growth | sc_working_wind, sc_home_routes, sc_ordered_travel, T_VINES_CHECKS, T_SELFTEST, T_FUZZ, T_HOME_GROWTH_RANGE, T_HOME_GROWTH_OBSERVATION, T_HOME_SCENE_RANGE | - | yes |
| hoard | live_minimal | 6 | sc_hoard | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SELFTEST, T_GPT_FIXES, T_FUZZ, T_VINE_ROOMS_RANGE | - | yes |
| quench | live_minimal | 6 | sc_quench, floor_visual | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SELFTEST, T_FUZZ, T_VINE_ROOMS_RANGE | - | yes |
| sworn | live_minimal | 6 | sc_sworn | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_SIX_CHECKS, T_GPT_FIXES, T_VINE_ROOMS_RANGE | - | yes |
| shedding | live_minimal | 6 | sc_shedding | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_strangler, sc_weeper, sc_sleeper, sc_lure, T_EDGE_CHECKS, T_VINE_ROOMS_RANGE | - | yes |
| strangler | live_minimal | 6 | sc_strangler | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_weeper, sc_sleeper, sc_lure, T_ECOLOGY_CHECKS, T_VINE_ROOMS_RANGE | - | yes |
| weeper | live_minimal | 6 | sc_weeper | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_sleeper, sc_lure, T_VINES_CHECKS, T_VINE_ROOMS_RANGE | - | yes |
| sleeper | live_minimal | 6 | sc_sleeper, floor_visual | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_lure, T_STALL_FORMS_CHECKS, T_SELFTEST | - | yes |
| lure | live_minimal | 6 | sc_lure | sc_island_land, sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_sleeper, T_SELFTEST, T_VINE_ROOMS_RANGE | - | yes |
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
| vissler_arm_food | not_opened | 6 | sc_arm_food | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_ECOLOGY_RANGE | - | yes |
| thornhold_quills | not_opened | 6 | sc_thornhold_quill | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_THORNS_CHECKS, T_ECOLOGY_RANGE | - | yes |
| thornhold_den_stand | not_opened | 6 | sc_thornhold_den | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_THORNS_CHECKS, T_ECOLOGY_RANGE | - | yes |
| surrik_crustswim | not_opened | 6 | sc_surrik | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_ECOLOGY_CHECKS, T_ECOLOGY_RANGE | - | yes |
| ribbonwhip_wind_concealment | not_opened | 6 | sc_concealment, sc_bloom | sc_stall_wait, sc_lee_reveal, sc_stall_predation, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_SAVED_RANGE | - | yes |
| shirrel_glide | not_opened | 6 | sc_shirrel_flight | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_rollbug, ix_ecology_places, T_EDGE_CHECKS, T_SAVED_RANGE | - | yes |
| shirrel_flight_art | not_opened | 6 | sc_shirrel_flight | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_rollbug, ix_ecology_places, T_EDGE_CHECKS | - | yes |
| rollbug_carrion | not_opened | 6 | sc_rollbug | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, ix_ecology_places, T_STAGE3_BATCH, T_ECOLOGY_RANGE | - | yes |
| ruin_injections | later | 6 | sc_ruins | T_STAGE3_BATCH | - | yes |
| wind_vaporator | later | 6 | sc_vaporator | T_WIND_WITNESS_CHECKS, T_WEATHER_RANGE | - | yes |
| scavenger_camps | later | 6 | sc_camps | T_STAGE3_BATCH | - | yes |
| fire_stamping | not_opened | 6 | sc_stamping, ix_fire_accountability | sc_fire_bias, sc_maker | - | yes |
| calling_pyre | later | 6 | sc_pyre_beliefs, sc_pyre_ritual | T_SAVED_RANGE | - | yes |
| save_aliases | out | 6 | sc_removed_save_preservation | T_REMOVALS | - | yes |
| acoustic_payload | live_minimal | 6 | sc_acoustic_payload | T_SAVED_RANGE | - | yes |
| proximity_hatch | live_minimal | 6 | sc_proximity_hatch | T_SELFTEST | - | yes |
| settings | not_opened | 6 | sc_settings | T_RUNTIME_OBSERVER_COLLECTION, T_SCENE_RECOVERY, T_SELFTEST, T_FAUNA_BEHAVIOURS, T_SHIRREL_GLIDE, T_WILDLIFE_ZERO_PATHS, T_SAVED_FAMILY_LOOK, T_SAVED_RANGE, T_SWEETLINE_RANGE, T_LOADED_PAYLOAD_RANGE, T_VINE_ROOMS_RANGE, T_WEATHER_RANGE, T_HOME_GROWTH_RANGE, T_HOME_GROWTH_OBSERVATION, T_HOME_ISLANDS_RANGE, T_STALL_FORMS_PRODUCER, T_ECOLOGY_RANGE, T_FIRE_FAMILY | - | yes |
| dependable_home_routes | approved | 6 | sc_home_routes, ix_route_growth | sc_working_wind, sc_ordered_travel, T_HOME_SCENE_RANGE | - | yes |
| ordered_crossing_policy | approved | 6 | sc_ordered_travel, ix_route_growth | sc_working_wind, sc_home_routes, T_HOME_SCENE_RANGE | - | yes |
| fire_maker_witness_trail | approved | 6 | sc_maker, ix_fire_accountability | sc_fire_bias, sc_stamping | - | yes |
| premium_dead_cane | approved | 6 | sc_cane_fuel | sc_tree_landmark, sc_tree_shed, sc_tree_scratch, sc_tree_healing, sc_tree_bank, sc_felt_comfort, sc_tree_traces, sc_smother_claim, ix_materials | - | yes |
| shokka_ambush | approved | 6 | sc_shokka | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_EDGE_CHECKS, T_ECOLOGY_RANGE | - | yes |
| fuzzviper_ambush | approved | 6 | sc_fuzzviper | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_ECOLOGY_RANGE | - | yes |
| ribbonwhip_canopy_route | approved | 6 | sc_ribbon_route | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_ECOLOGY_RANGE | - | yes |
| pillowmoss_wet_spot | approved | 6 | sc_pillowmoss | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_SELFTEST, T_ECOLOGY_RANGE | - | yes |
| tanglefuzz_den_ecology | approved | 6 | sc_tanglefuzz | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_SIX_CHECKS, T_ECOLOGY_RANGE | - | yes |
| cruststar_grazing_ecology | approved | 6 | sc_cruststar | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_ECOLOGY_RANGE | - | yes |
| vissler_finite_arm_regrowth | approved | 6 | sc_arm_regrowth | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_ecology_places, T_ECOLOGY_RANGE | - | yes |
| bark_wardens_removed | out | 6 | sc_cuts | - | - | yes |
| farmer_camps_removed | out | 6 | sc_cuts | - | - | yes |
| sweetline_scratching_healing | approved | 6 | sc_tree_healing | sc_tree_landmark, sc_tree_shed, sc_tree_scratch, sc_tree_bank, sc_felt_comfort, sc_tree_traces, sc_smother_claim, sc_cane_fuel, ix_materials, T_SIX_CHECKS | - | yes |
| route_observer | offline | 4-5 | sc_route_observer | T_STAGE3_BATCH | - | yes |
| witness_observer | offline | 4-5 | sc_witness_observer | T_WIND_WITNESS_CHECKS | - | yes |
| economy_observer | offline | 4-5 | sc_economy_observer | sc_economy_production_observer | - | yes |
| wind_plain | live_minimal | 6 | sc_wind_plain, floor_visual | T_SELFTEST, T_WEATHER_RANGE | - | yes |
| gale_drawing | live_minimal | 6 | sc_gale_drawing, floor_visual | T_SELFTEST, T_WEATHER_RANGE | - | yes |
| wind_audio | live_minimal | 6 | sc_wind_audio | T_WIND_WITNESS_CHECKS, T_WEATHER_RANGE | - | yes |
| working_wind | live_minimal | 6 | sc_working_wind | T_SELFTEST, T_HOME_SCENE_RANGE | - | yes |
| raid_weight | quicktest | 6 | sc_raid_weight | T_SELFTEST, T_WEATHER_RANGE | - | yes |
| scent | live_minimal | 6 | sc_scent | T_FUZZ, T_STAGE3_BATCH, T_WEATHER_RANGE | - | yes |
| fire_bias | live_minimal | 6 | sc_fire_bias | - | - | yes |
| stall_wait | live_minimal | 6 | sc_stall_wait | T_STALL_FORMS_CHECKS, T_SELFTEST, T_SAVED_RANGE, T_STALL_FORMS_PRODUCER | - | yes |
| concealment | live_minimal | 6 | sc_concealment | T_SAVED_RANGE | - | yes |
| lee_reveal | live_minimal | 6 | sc_lee_reveal | T_SELFTEST | - | yes |
| stall_predation | live_minimal | 6 | sc_stall_predation | T_STALL_FORMS_CHECKS, T_SELFTEST, T_STALL_FORMS_PRODUCER | - | yes |
| island_land | live_minimal | 6 | sc_island_land | T_SELFTEST, T_HOME_SCENE_RANGE | - | yes |
| creep | live_minimal | 6 | sc_creep | T_SELFTEST, T_HOME_SCENE_RANGE | - | yes |
| home_routes | live_minimal | 6 | sc_home_routes | T_HOME_SCENE_RANGE | - | yes |
| ordered_travel | live_minimal | 6 | sc_ordered_travel | T_SELFTEST, T_HOME_SCENE_RANGE | - | yes |
| vine_contact | live_minimal | 6 | sc_vine_contact | T_VINES_CHECKS | - | yes |
| dripping | live_minimal | 6 | sc_dripping | T_SCENE_RECOVERY, T_SELFTEST, T_SITE | - | yes |
| hollow | live_minimal | 6 | sc_hollow | T_SELFTEST, T_LOADED_PAYLOAD_RANGE | - | yes |
| crown | live_minimal | 6 | sc_crown | T_CROWN_KERNEL, T_SELFTEST, T_GPT_FIXES, T_VINE_CROWN_OWNER, T_VINE_ROOMS_RANGE | - | yes |
| smother_claim | live_minimal | 6 | sc_smother_claim | T_PROOF_CLOCK, T_STALL_FORMS_CHECKS, T_SELFTEST, T_SAVED_RANGE, T_STALL_FORMS_PRODUCER | - | yes |
| cane_fuel | live_minimal | 6 | sc_cane_fuel | - | - | yes |
| tree_landmark | live_minimal | 6 | sc_tree_landmark, floor_visual | T_ECOLOGY_CHECKS, T_SELFTEST, T_SWEETLINE_RANGE | - | yes |
| tree_shed | live_minimal | 6 | sc_tree_shed | T_SIX_CHECKS, T_SWEETLINE_RANGE | - | yes |
| tree_scratch | live_minimal | 6 | sc_tree_scratch | T_SIX_CHECKS | - | yes |
| tree_healing | live_minimal | 6 | sc_tree_healing | T_SIX_CHECKS | - | yes |
| tree_bank | live_minimal | 6 | sc_tree_bank | T_ECOLOGY_CHECKS | - | yes |
| tree_traces | live_minimal | 6 | sc_tree_traces | T_SIX_CHECKS | - | yes |
| native_cast | live_minimal | 6 | sc_native_cast, floor_payload | T_SELFTEST, T_SAVED_RANGE | - | yes |
| bloom | live_minimal | 6 | sc_bloom | T_ECOLOGY_KERNEL, T_ECOLOGY_CHECKS, T_SELFTEST, T_FAUNA_BEHAVIOURS, T_FUZZ, T_SAVED_RANGE | - | yes |
| arm_regrowth | live_minimal | 6 | sc_arm_regrowth | T_ECOLOGY_RANGE | - | yes |
| arm_food | live_minimal | 6 | sc_arm_food | T_ECOLOGY_RANGE | - | yes |
| thornhold_quill | live_minimal | 6 | sc_thornhold_quill | T_THORNS_CHECKS, T_ECOLOGY_RANGE | - | yes |
| thornhold_den | live_minimal | 6 | sc_thornhold_den | T_THORNS_CHECKS, T_ECOLOGY_RANGE | - | yes |
| surrik | live_minimal | 6 | sc_surrik | T_ECOLOGY_CHECKS, T_FAUNA_BEHAVIOURS, T_ECOLOGY_RANGE | - | yes |
| shokka | live_minimal | 6 | sc_shokka | T_EDGE_CHECKS, T_ECOLOGY_RANGE | - | yes |
| fuzzviper | live_minimal | 6 | sc_fuzzviper | T_ECOLOGY_RANGE | - | yes |
| ribbon_route | live_minimal | 6 | sc_ribbon_route | T_SELFTEST, T_SAVED_RANGE, T_ECOLOGY_RANGE | - | yes |
| pillowmoss | live_minimal | 6 | sc_pillowmoss | T_SELFTEST, T_ECOLOGY_RANGE | - | yes |
| tanglefuzz | live_minimal | 6 | sc_tanglefuzz | T_SIX_CHECKS, T_ECOLOGY_RANGE | - | yes |
| cruststar | live_minimal | 6 | sc_cruststar | T_SELFTEST, T_ECOLOGY_RANGE | - | yes |
| shirrel_flight | live_minimal | 6 | sc_shirrel_flight | T_EDGE_CHECKS | - | yes |
| rollbug | live_minimal | 6 | sc_rollbug | T_SELFTEST, T_FAUNA_BEHAVIOURS, T_STAGE3_BATCH, T_ECOLOGY_RANGE | - | yes |
| stamping | live_minimal | 6 | sc_stamping | T_SAVED_RANGE | - | yes |
| maker | live_minimal | 6 | sc_maker | T_FIRE_OBSERVATION, T_RUNTIME_OBSERVER_COLLECTION, T_WIND_WITNESS_CHECKS, T_THORNS_CHECKS, T_SIX_CHECKS, T_EDGE_CHECKS, T_SELFTEST, T_SAVED_RANGE, T_LOADED_MAP_FLIGHTS, T_FIRE_ACCOUNTABILITY, T_FIRE_FAMILY | - | yes |
| cuts | live_minimal | 6 | sc_cuts, sc_removed_save_preservation, floor_payload, floor_recovery | T_REMOVALS, T_SAVED_RANGE | - | yes |
| colony_walk | live_minimal | 6 | sc_colony_walk, floor_runtime, sc_settings, floor_persistence | T_COLONY_WALK_DRIVER, T_SELFTEST, T_SAVED_RANGE | - | yes |

## Tests

| test | kind | stage | file::entry | today | item |
|---|---|---|---|---|---|
| T_FORMS_TIMING | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_forms_timing.py | PASS | - |
| T_CROWN_KERNEL | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_crown_kernel.py | PASS | - |
| T_NATIVE_HATCHER_PROGRESS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_native_hatcher_progress.py | PASS | - |
| T_OBSERVER_SCOPE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_observer_scope.py | PASS | - |
| T_SEALED_RUNTIME_WIRING | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_sealed_runtime_repairs.py | PASS | - |
| T_NATIVE_TIMING | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_production_timing.py | PASS | - |
| T_NATIVE_TIMING_API | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_production_timing_compile.py | PASS | - |
| T_TERMINAL_OBSERVATION | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_terminal_damage_native.py | PASS | - |
| T_OBSERVATION_JSON | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_observation_json.py | PASS | - |
| T_OBSERVER_ABI | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_observer_packaging.py | PASS | - |
| T_HOME_WALK_NATIVE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_home_walk_tap_native.py | PASS | - |
| T_FIRE_OBSERVATION | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_fire_observation.py | PASS | - |
| T_FIRE_API | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_fire_observation_compile.py | PASS | - |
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
| T_SAVED_FAMILY_LOOK | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_saved_family_look.py | PASS | - |
| T_SAVED_FAMILY_HOOKS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_saved_family_hooks.py | PASS | - |
| T_VINE_CROWN_OWNER | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_vine_crown_owner.py | PASS | - |
| T_VINE_NATIVE_API | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_vine_draft_compile.py | PASS | - |
| T_NATIVE_PROGRESS_SCOPE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_native_progress_scope.py | PASS | - |
| T_SAVED_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_saved_range.py | PASS | - |
| T_RIPPLE_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_ripple_range.py | PASS | - |
| T_RIPPLE_TARGETING | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_ripple_targeting.py | PASS | - |
| T_RIPPLE_NATIVE_API | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_ripple_native_compile.py | PASS | - |
| T_VINE_STARTUP | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_vine_startup.py | PASS | - |
| T_SWEETLINE_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_sweetline_range.py | PASS | - |
| T_LOADED_PAYLOAD_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_loaded_payload_range.py | PASS | - |
| T_PERSISTENCE_CYCLES | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_persistence_cycles.py | PASS | - |
| T_VINE_ROOMS_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_vine_rooms_range.py | PASS | - |
| T_WEATHER_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_weather_plain_range.py | PASS | - |
| T_HOME_ROUTES_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_home_routes_range.py | PASS | - |
| T_HOME_WORKLOAD_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_home_workload_range.py | PASS | - |
| T_HOME_GROWTH_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_home_growth_range.py | PASS | - |
| T_HOME_GROWTH_OBSERVATION | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_home_growth_observation.py | PASS | - |
| T_HOME_ISLANDS_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_home_islands_range.py | PASS | - |
| T_HOME_WIND_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_home_wind_range.py | PASS | - |
| T_HOME_SCENE_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_home_scene_range.py | PASS | - |
| T_LOADED_MAP_FLIGHTS | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_loaded_map_flights.py | PASS | - |
| T_STALL_FORMS_PRODUCER | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_stall_forms_producer.py | PASS | - |
| T_ECOLOGY_RANGE | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_ecology_range.py | PASS | - |
| T_FIRE_ACCOUNTABILITY | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_fire_accountability_range.py | PASS | - |
| T_FIRE_FAMILY | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_fire_family_range.py | PASS | - |
| T_HOME_WALK_TAP | offline | 4-5 | src/RimMandrake/LeaningScrub/selftest_home_walk_tap.py | PASS | - |
| look_existing_home | live_minimal | 6 | src/RimMandrake/LeaningScrub/northstar/venomvine_islands_live.py::stage | entry present | SCRUB_PROVE_ROUTES_AND_SAVED_JOURNEY |
| sc_wind_plain | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_gale_drawing | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_wind_audio | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_working_wind | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_gale_exposure | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_raid_weight | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_scent | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_fire_bias | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_stall_wait | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_concealment | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_lee_reveal | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_stall_predation | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_island_land | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_creep | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_home_routes | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ROUTES_AND_SAVED_JOURNEY |
| sc_ordered_travel | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ROUTES_AND_SAVED_JOURNEY |
| sc_vine_contact | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_NINE_BARS_LEFT |
| sc_dripping | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_twitcher | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_hollow | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_crown | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_rearing | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_walking | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_NINE_BARS_LEFT |
| sc_hoard | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_quench | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_sworn | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_shedding | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_strangler | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_weeper | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_NINE_BARS_LEFT |
| sc_sleeper | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_lure | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_smother_claim | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_cane_fuel | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_tree_landmark | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_tree_shed | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_tree_scratch | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_tree_healing | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_tree_bank | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_felt_comfort | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_tree_traces | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_native_cast | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_bloom | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_arm_regrowth | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_arm_food | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_thornhold_quill | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_thornhold_den | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_surrik | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_shokka | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_fuzzviper | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_ribbon_route | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_pillowmoss | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_tanglefuzz | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_cruststar | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_shirrel_flight | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_rollbug | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| sc_ruins | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_vaporator | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_camps | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_stamping | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_maker | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_pyre_beliefs | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_pyre_ritual | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_settings | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_cuts | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_route_observer | offline | 4-5 | src/RimMandrake/LeaningScrub/validation.py::scene_route_observer | PASS | SCRUB_PROVE_ROUTES_AND_SAVED_JOURNEY |
| sc_witness_observer | offline | 4-5 | src/RimMandrake/LeaningScrub/validation_wind_witness.py::scene_witness_observer | PASS | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| sc_economy_observer | offline | 4-5 | src/RimMandrake/LeaningScrub/validation.py::scene_economy_observer | PASS | SCRUB_PROVE_VINE_FORMS_AND_CRAFT |
| sc_colony_walk | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ROUTES_AND_SAVED_JOURNEY |
| sc_removed_save_preservation | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_acoustic_payload | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_proximity_hatch | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| ix_route_growth | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ROUTES_AND_SAVED_JOURNEY |
| ix_conceal_hunt | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| ix_materials | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| ix_fire_accountability | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_WIND_FIRE_AND_RITUAL |
| ix_ecology_places | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_ECOLOGY_AND_TREE_PRODUCTS |
| floor_runtime | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| floor_persistence | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| floor_payload | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| floor_visual | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| floor_recovery | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | SCRUB_PROVE_SETTINGS_AND_COMPATIBILITY |
| sc_economy_production_observer | live_minimal | 6 | src/RimMandrake/LeaningScrub/saved_range.py::read | entry present | RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT |
| LOOK_STAGE8 | look | 8 | - | Stage 8: the owner's own walk | - |

## Held statements placed

| source row | bars | tests | note |
|---|---|---|---|
| design/RimMandrake/validation_holding/owner_look_defects_2026-11-12.md row 26 | biome_cast | sc_native_cast, LOOK_STAGE8 | a question, not a defect: the dinosaur he saw in big pit BP3 is RM_Segnosaurus, LeaningScrub's absorbed fauna (RM_Absorbed_Segnosaurus.xml); the pit-site wildlife clear landed a09040a09e; the cast's presence and natural generation are what sc_native_cast decides, and he judges whether it belongs at the walk |
