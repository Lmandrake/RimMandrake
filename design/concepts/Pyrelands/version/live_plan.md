# Live plan: Pyrelands 0.3.0

The smallest set of dense scenarios that decides every locked bar, written after the build and the offline tests are complete and before any live test (`CLAUDE.md` §The test is built with the item; the live tests come last). One scenario stages one place where many bars act at the same time. Write each PASS and FAIL reading before the run.

version: 0.3.0

## Scenarios

| scenario | runs | bars | PASS reads | FAIL reads |
|---|---|---|---|---|
| upwind_burn_and_front | sc_burn_comes_from_upwind, sc_burn_line_walks, sc_fire_catches_and_runs, sc_scorchfruit, sc_grass_regrows, sc_roofed_grass_declines, sc_rite_hook_alone | burn_comes_from_upwind, burn_line_walks, inv_burn_line_fire_clock, fire_catches_and_runs, scorchfruit_born_of_fire, inv_scorchfruit, grass_carpets_and_regrows, inv_embergrass_regrow, roofed_grass_declines_visibly, fire_rite_hook_silent_alone, inv_fire_rite_hook | Across 3 Ignition wind bearings and calm, TryStartFront lights an upwind fuelled edge (upwind dot >= 0.50), the Burn letter targets the lit cell, the head advances downwind at shipped pace, scorch-fruit pods crack behind flame and rot within a day, burned ember grass regrows within days while roofed grass wilts and dies, and fire-rite hook stays null/silent without Tribes; 0 Player.log errors. | Front lights downwind or with no upwind fuel (or sends a letter when disabled/waiting), burn stalls immediately, scorch-fruit spawns away from flame or fails to rot, roofed grass survives indefinitely, rite hook throws or fires without Tribes, or new Player.log error appears. |
| ash_skies_and_smoke | sc_one_ash_one_smoke_harm, sc_fire_dusts_ash, sc_ash_watered, sc_burn_compounds, sc_grass_seen_under_ash, sc_three_skies, sc_no_rain, sc_smoke_weather_chokes | one_ash_one_smoke_harm, ash_ground_and_blowing_ash, ash_fertile_when_watered, fresh_burn_compounds_with_black_rain, inv_ash_field, grass_still_seen_under_ash, three_skies, no_ordinary_rain, inv_weather, pyre_smoke_weather_chokes | Under Ash Fall and grass fire, Ignition ashDepth rises while vanilla sandGridMax == 0.0; dry ash reads ~70%, watered ~140%, fresh burn + black rain compounds up to ~190% and fades over 6 days; black rain washes >= 2x clear loss and douses pad fires while ordinary rain never rolls; grass is visible under ordinary ash (<= 0.50) and hidden under very deep ash (HIS-3); Choking Smoke applies only RM_SmokeInhalation (0 RM_FE_SmokeChoke) outdoors while a closed clean room stays clear; 0 Player.log errors. | Vanilla sandGridMax > 0 during Ash Fall or Ignition ashDepth stays 0; fertility stays flat at 70% when watered/burned; ordinary rain occurs or black rain fails to wash/douse; grass vanishes under ordinary ash; RM_FE_SmokeChoke appears on any pawn or closed-room pawn takes smoke harm; or new Player.log error appears. |
| fauna_and_fire_cast | sc_firehawk, firehawk_first_sighting_letter, firehawk_crestfeather_yield, sc_furnace, sc_ashwallow, sc_heat_dome, sc_ullai, sc_flamefang_venom | firehawk_lights_ahead, inv_firehawk_ember, inv_firehawk_hunt_rewards, furnacebeast_warms, inv_furnacebeast, ashwallow_dives_unharmed, inv_burrowers_heat_dome, ullai_graze_old_burns, inv_ullai_herd_giant, flamefang_bite_carries_venom | Fire-hawk ember carry triggers one sighting letter and submits fire via Ignition; butchered fire-hawk yields RM_PristineFirehawkCrestfeather; furnace-beast warms its chilled pen above empty control and smoulders grass bed; ashwallow dives ahead of fire unharmed and curls into dome on heat hit; ullai herd gravitates to fresh burns; flamefang bite inflicts venom hediff without instant unrelated death; 0 Player.log errors. | Fire-hawk fails to submit fire or letter fires twice/never; crestfeather absent on butcher; furnace-beast pen does not warm or bed never ignites; ashwallow flees instead of diving/doming or burns in dome; ullai ignores burns; flamefang bite leaves no venom hediff; or new Player.log error appears. |
| site_roster_ruins_and_sand | sc_populations, sc_foreign_arrivals, sc_ruins, sc_sand_shovel | populations_are_the_biomes_own, inv_biome_self_contained, inv_plant_roster, inv_animal_roster, ullai_cross_the_map_as_vanilla_herds, ruins_stand_blackened, inv_ruins_scorched, sand_shovel_yields_glass_sand, inv_sand_shovel | Fresh Pyrelands map spawns only allowlisted wild flora and native fauna (zero foreign arrivals, vanilla ullai herd migration intact); scorched ruins show charred/sooted floors via ProbeCharred and Ignition ash; shovelling Pyrelands sand yields RM_GlassSand and converts the cell to gravel; 0 Player.log errors. | Foreign plant or animal species spawn natively; ruins have 0 charred/sooted floors; sand shovelling yields no glass sand or leaves sand infinite; or new Player.log error appears. |
| reload_and_fire_sense | sc_reload_keeps_the_burn, sc_fire_sense | walk_season_on_the_pyre | Save and reload preserves active burn state, migrates any saved sand-grid ash into Ignition's ash store once (leaving sandGrid 0), and colonists avoid/step clear of active Ignition flames without suicidal pathing; 0 Player.log errors. | Reload drops burn state, leaves duplicate ash in sandGrid, colonists walk into open flame without reacting, or new Player.log error appears. |

## Matrix

| bar | decided by |
|---|---|
| inv_biome_self_contained | site_roster_ruins_and_sand, offline: T_LINT |
| inv_plant_roster | site_roster_ruins_and_sand, offline: T_ALLOWLIST, offline: T_LINT |
| inv_embergrass_regrow | upwind_burn_and_front |
| inv_animal_roster | site_roster_ruins_and_sand |
| inv_ash_field | ash_skies_and_smoke |
| inv_burn_line_fire_clock | upwind_burn_and_front, offline: T_FUZZ |
| inv_scorchfruit | upwind_burn_and_front |
| inv_ruins_scorched | site_roster_ruins_and_sand |
| inv_firehawk_ember | fauna_and_fire_cast, offline: T_PREINIT_ENDJOB_OFFLINE |
| inv_furnacebeast | fauna_and_fire_cast, offline: T_FURNACE_WARMTH |
| inv_burrowers_heat_dome | fauna_and_fire_cast |
| inv_ullai_herd_giant | fauna_and_fire_cast |
| inv_weather | ash_skies_and_smoke, offline: T_DEFS_OFFLINE |
| inv_firebreak_firefoam | offline: T_CUT_STAYS_CUT |
| inv_sand_shovel | site_roster_ruins_and_sand |
| inv_lightning_breaker | offline: T_CUT_STAYS_CUT |
| inv_fire_rite_hook | upwind_burn_and_front |
| inv_settings_gate | offline: T_SETTINGS_SWEEP_OFFLINE, offline: T_SETTINGS_SCREENS, offline: T_SITE |
| inv_art_and_text | offline: RECORD_ART_SHEET, offline: T_DEFS_OFFLINE |
| inv_firehawk_hunt_rewards | fauna_and_fire_cast, offline: T_FH_LETTER, offline: T_FH_CRESTFEATHER |
| fire_catches_and_runs | upwind_burn_and_front, offline: T_FIRE_PACE_MODEL_OFFLINE |
| roofed_grass_declines_visibly | upwind_burn_and_front, offline: T_ROOF_WITHER_OFFLINE |
| pyre_smoke_weather_chokes | ash_skies_and_smoke, offline: T_SMOKE_WEATHER_ACCEPT |
| mechanics_switch_plain_no_biome | offline: T_CONDITIONS_NOT_BIOME_OFFLINE, offline: T_SETTINGS_SWEEP_OFFLINE, offline: T_SETTINGS_SCREENS |
| crestfeather_has_its_own_look | offline: T_CRESTFEATHER_OWN_ART_OFFLINE |
| grass_still_seen_under_ash | ash_skies_and_smoke, offline: T_GRASS_HIDE_DEPTH_OFFLINE |
| burn_comes_from_upwind | upwind_burn_and_front, offline: T_BURN_UPWIND_FIXTURE_OFFLINE |
| one_ash_one_smoke_harm | ash_skies_and_smoke, offline: T_PYRELANDS_ONE_STORE_CENSUS_OFFLINE |
| burn_line_walks | upwind_burn_and_front |
| ash_ground_and_blowing_ash | ash_skies_and_smoke |
| ash_fertile_when_watered | ash_skies_and_smoke |
| fresh_burn_compounds_with_black_rain | ash_skies_and_smoke |
| grass_carpets_and_regrows | upwind_burn_and_front |
| scorchfruit_born_of_fire | upwind_burn_and_front |
| populations_are_the_biomes_own | site_roster_ruins_and_sand, offline: T_ALLOWLIST |
| ruins_stand_blackened | site_roster_ruins_and_sand |
| firehawk_lights_ahead | fauna_and_fire_cast |
| furnacebeast_warms | fauna_and_fire_cast, offline: T_FURNACE_WARMTH |
| ashwallow_dives_unharmed | fauna_and_fire_cast |
| ullai_graze_old_burns | fauna_and_fire_cast |
| three_skies | ash_skies_and_smoke |
| no_ordinary_rain | ash_skies_and_smoke, offline: T_DEFS_OFFLINE |
| ash_fertility_probe | offline: T_ASH_PROBE_OFFLINE |
| walk_season_on_the_pyre | reload_and_fire_sense |
| sand_shovel_yields_glass_sand | site_roster_ruins_and_sand |
| fire_rite_hook_silent_alone | upwind_burn_and_front |
| biome_text_says_engineered | offline: T_DEFS_OFFLINE |
| flamefang_bite_carries_venom | fauna_and_fire_cast |
| ullai_cross_the_map_as_vanilla_herds | site_roster_ruins_and_sand, offline: T_ULLAI_HERD_MIGRATES, offline: T_CUT_STAYS_CUT |

## Standing saves

Each live check LOADS its standing save first, then stages its own pad on that save. The pad is staged on the loaded save because the check's claim consumes the pad; a save with the pad already staged would save only the seconds of staging. The saves and their bays are in `design/concepts/Pyrelands/version/range_saves.json` (`python3 src/RimMandrake/Utils/range_saves.py show Pyrelands`). The scene route (`src/RimMandrake/Utils/scene_sitting_run.py`, `pre_for`) reloads each scene's own save; `selftest_pyrelands_standing_saves.py` holds the route to the bays.

| save | checks | load (Steve1, from the clone root) |
|---|---|---|
| `NS_Pyrelands_site_1_417df172fdb5_v030q` (quiet: no wild animals, loads at 10.9h, 0 interferers) | every check not named on the row below | `python.exe src/RimMandrake/Pyrelands/northstar_site.py --site 1 --fingerprint 417df172fdb5e402 --tag v030q --reload-only --tile 4326 --map-id 1` |
| `NS_Pyrelands_site_1_417df172fdb5_v030` (natural: the biome's own wild cast, loads at 13.2h) | sc_populations, sc_scorchfruit, P_animal_census, sc_foreign_arrivals: they read the biome's own fauna and flora | the same command with `--tag v030` |

Then run the check alone: `python.exe src/RimMandrake/Utils/northstar_driver/cli.py run --mod Pyrelands --plan src/RimMandrake/Pyrelands/northstar_plan.py --no-record --chains <the check's chains> --out <file>`.
