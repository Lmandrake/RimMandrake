# Live plan: DirectSun 0.1.0

The smallest set of dense scenarios that decides every locked bar, written after the build and the offline tests are complete and before any live test (`CLAUDE.md` §The test is built with the item; the live tests come last). One scenario stages one place where many bars act at the same time. Write each PASS and FAIL reading before the run.

version: 0.1.0

Five dense scenarios stage all 22 live checks of DirectSun 0.1.0 on the mod's small list (`small_list.json`, all five expansions, fixed-sun world). No scenario stages a raid (`raid_pause.py`: PAUSED) and no scenario stages held Stillsand or Contagion content. Offline-only bars (`inv_legacy_strip`, `inv_shade_lessons`) are decided by their certified offline tests.

## Scenarios

| scenario | runs | bars | PASS reads | FAIL reads |
|---|---|---|---|---|
| ds_mountain_camp_and_light | sc_mountain_bulk_and_height, sc_mountain_mined_and_unroofed, sc_mountain_band_drawn, sc_crops_in_shade, sc_panels_in_shade, sc_band_takes_heat_and_light, sc_readouts_name_cause, sc_whole_mountain_camp, C_tick_cost | inv_mountain_shade, mountain_long_shadow, inv_drawn_crown_shadow, mountain_band_drawn, inv_shade_takes_light, shade_takes_light, inv_shade_readable, shade_readable, whole_camp_under_the_mountain | Mountainous Desert tiles (mid E, low E, cold IceSheet) plus a high-E Long Shade tile above the pinned-sky clamp: massif band exceeds ridge band on each tile, both lengthen at lower E, unroofed rock outcrop matches a wall's lee with no mountain cause, mining under mountain roof leaves the band bit-identical and thin/thick roof cover colonists, unroofing an edge strip shortens only behind the strip, save/reload matches cell by cell. Drawn band matches grid band cells on every map including the clamped-sky Long Shade tile (`bandDrawn > 0`, 0 with `renderedCrownShadows` off while grid stays). Shaded rice and devilstrand grow slower than open and above 0, sun-lamp crop matches open, wild tree is not shaded by its own crown, glow grid reads equal in lee and open, solar panels order `0 < band < part < sun` and equalize with `shadeTakesLightEnabled` off. Every shade cause reads its plain word, shaded crop and panel inspect strings name cause and share (cleared when light-share is off). Whole camp runs on hot and cold tiles, second build order matches, 0 mod errors, and `RM_MapComponent_ShadeGrid` `maxMs < 50` on `map_comp_timing` both all-on and all-off. | Any of: massif band not longer than ridge, bands not longer at lower E, outcrop reading mountain cause, mining changing band, reload mismatch, unroofing not shortening band, drawn band missing cells or drawing with `renderedCrownShadows` off or following clamped sky, shaded crop stopping or matching open, lamp failing to restore growth, tree self-shaded, glow grid altered, panels out of order, readout or inspect line wrong, cold-tile herd dashing, mod error in log, or `maxMs >= 50`. |
| ds_sun_cover_and_casters | sc_sun_by_height, sc_cover_at_two_heights, sc_lee_of_solids, sc_creature_lee_moves, sc_colonist_shade_path, sc_sand_glare | inv_direct_sun_heat, sun_felt_by_height, inv_cover, cover_takes_sun, inv_wall_lee, inv_standing_lee_casters, inv_moving_shade, solid_things_cast_lee, inv_sun_pathing, colonists_keep_to_shade, inv_sand_glare, sand_glare | Three tiles (hot high E, low E, cold IceSheet < 0 C) plus Desert and TemperateForest sand/paving sites: open colonist offset tracks `55 * sin(E)` within tolerance and adds identically to felt `AmbientTemperature` on every map including cold, hot open colonist gains Heatstroke while roofed does not, Overcast dims offset and Clear restores it, `sunHeatEnabled` off zeroes offset. Roof reads 0 offset, tent and parasol cut offset by > 50% at both high and low E, stepping out restores open offset, `parasolShadeEnabled` off restores open offset. Wall, rock, mast and awning cast lees along one shared shadow vector, lengthening at lower E (`mast > wall == rock > 0`), up-sun mirror cells read open, `sunShieldEnabled` off stops mast while wall keeps casting. `RM_Harrok` moving lee follows the walking pawn and clears vacated cells (`movingShadeEnabled` off clears it). Undrafted colonist detours through shaded strip while drafted walks straight (`sunPathingEnabled` off walks straight). On both Desert and TemperateForest, bare colonist on sunlit natural sand gains `RM_GlareBlind` while paved-over-sand and `RM_SunGogglesGlass` colonists gain none, shaded sand keeps glare floor > 0.05 while shaded paving reads <= 0.01 (`sandGlareEnabled` off clears both). | Any of: offset deviating from `55 * sin(E)`, felt temp ignoring offset on cold map, roofed colonist gaining Heatstroke, Overcast not dimming, cover failing or parasol row inert, lees disagreeing in direction or rock != wall or mast <= wall or up-sun shaded, harrok leaving stale shade or ignoring `movingShadeEnabled` off, undrafted walking open or drafted detouring, glare missing on forest sand or hitting paved/goggles colonist or persisting with `sandGlareEnabled` off. |
| ds_forest_crowns_and_herds | sc_crown_disc_and_felling, sc_forest_floor, sc_animals_dash | inv_tree_crowns, crowns_shade_ground, inv_shade_hop, animals_dash_shade | High-E and low-E cleared tree sites, dense TropicalRainforest stand beside a 21x21 clearing, and hot Desert, TemperateForest, and gentle-sun (< 10 deg) Desert herd arenas: single grown tree's crown disc shifts down-sun by `hc * cot(E)` (covering trunk at high E, shifted beside trunk at low E), felling clears disc, up-sun cell reads 0 canopy. Over 50% of dense stand floor reads canopy shade, clearing centre reads 0 canopy, walk through stand is mostly shaded, `treeCanopyShadeEnabled` off drops stand canopy to 0. Wild herds dash (`RM_ShadeDash`) between patches on hot Desert and TemperateForest maps, never dash with `shadeHopEnabled` off, and graze without dashing under the gentle terminator sun. | Any of: crown disc failing to shift with E or remaining after felling, up-sun canopy > 0, dense stand <= 50% crown shade, clearing centre shaded, canopy persisting with row off, no dash on hot maps (UNMEASURED/COULD NOT LOOK), or any dash with `shadeHopEnabled` off or under the gentle sun. |
| ds_fixed_sun_and_biomes | sc_sun_stands_still, sc_same_numbers_every_biome, sc_air_heat_not_cooled | inv_fixed_sun, inv_sky_light, sun_stands_still, inv_air_heat, one_rule_every_map | Fixed-sun world across game hours on day tile, west-terminator and east day-rim tiles of like E, regenerated across biomes on one tile, and The Forge with air heat on/off: sun elevation, bearing, sky glow and world-view sun direction stay constant as ticks advance, west and east rim glows match (differing when `tidalSunGlowByGeometry` is off), sun flare shows on day side and hides behind planet on night side (`sunFlareHiddenBehindPlanet` off draws it). Regenerating one tile across biomes gives identical E, exposure, lee length and `SunOffsetFor` with consistent cover deltas. On The Forge, air heat raises outdoor air temperature while shade cools only Direct Sun's offset; switching air heat off leaves exposure and sun offset unchanged. | Any of: elevation/bearing/glow drifting over hours, west != east rim glow, flare shining through planet, different biomes on one tile giving different E/lee/offset, shade cooling air heat, or toggling air heat changing exposure/sun offset. |
| ds_settings_switches | sc_settings_each_off | inv_settings, inv_decoy_tarp, inv_mirage, inv_shade_haze, switches_off_cleanly | Mountainous Desert camp map at shipped defaults: `decoyShadeEnabled` and `smokeHazeEffectsEnabled` read false at start and `RM_DecoyShadeTarp` is hidden from build menu in god mode (shown when `decoyShadeEnabled` is toggled on). Switching each Direct Sun row off in turn removes only the part it owns at its documented scope and leaves unrelated parts intact; toggling quiet rows moves no camp shade; running one full game day (60,000 ticks) with every Direct Sun row off leaves no sun heat/shade active and logs 0 mod errors. | Any of: shipped default wrong, decoy tarp visible in build menu at defaults, a row failing to disable its own part or disabling another row's part, a quiet row changing camp shade, or any shade/heat remaining or mod error logged over the all-off day. |

## Matrix

| bar | decided by |
|---|---|
| inv_direct_sun_heat | ds_sun_cover_and_casters, offline: T_SUN_HEAT, offline: T_DIRECT_SUN |
| inv_fixed_sun | ds_fixed_sun_and_biomes, offline: T_PLANET_FIXED_SUN |
| inv_cover | ds_sun_cover_and_casters |
| inv_wall_lee | ds_sun_cover_and_casters, offline: C_cast_length |
| inv_standing_lee_casters | ds_sun_cover_and_casters |
| inv_tree_crowns | ds_forest_crowns_and_herds, offline: T_TREE_CROWNS |
| inv_shade_readable | ds_mountain_camp_and_light |
| inv_drawn_crown_shadow | ds_mountain_camp_and_light |
| inv_mountain_shade | ds_mountain_camp_and_light, offline: C_mountain_fake_map |
| inv_air_heat | ds_fixed_sun_and_biomes, offline: T_DIRECT_SUN |
| inv_moving_shade | ds_sun_cover_and_casters |
| inv_shade_hop | ds_forest_crowns_and_herds |
| inv_sand_glare | ds_sun_cover_and_casters, offline: T_SUN_HEAT |
| inv_mirage | ds_settings_switches |
| inv_shade_haze | ds_settings_switches, offline: C_no_condition_lengthens |
| inv_sun_pathing | ds_sun_cover_and_casters |
| inv_decoy_tarp | ds_settings_switches, offline: C_settings_defaults |
| inv_shade_lessons | offline: T_SHADE_LESSONS |
| inv_sky_light | ds_fixed_sun_and_biomes, offline: T_PLANET_FIXED_SUN |
| inv_settings | ds_settings_switches, offline: C_settings_defaults |
| inv_legacy_strip | offline: T_DIRECT_SUN |
| inv_shade_takes_light | ds_mountain_camp_and_light, offline: C_light_share |
| sun_felt_by_height | ds_sun_cover_and_casters, offline: T_SUN_HEAT |
| sun_stands_still | ds_fixed_sun_and_biomes, offline: T_PLANET_FIXED_SUN |
| cover_takes_sun | ds_sun_cover_and_casters |
| solid_things_cast_lee | ds_sun_cover_and_casters, offline: C_cast_length |
| crowns_shade_ground | ds_forest_crowns_and_herds, offline: T_TREE_CROWNS |
| mountain_long_shadow | ds_mountain_camp_and_light, offline: C_mountain_fake_map, offline: C_band_rebuild_equal |
| mountain_band_drawn | ds_mountain_camp_and_light |
| shade_takes_light | ds_mountain_camp_and_light, offline: C_light_share |
| shade_readable | ds_mountain_camp_and_light |
| animals_dash_shade | ds_forest_crowns_and_herds |
| colonists_keep_to_shade | ds_sun_cover_and_casters |
| sand_glare | ds_sun_cover_and_casters, offline: T_SUN_HEAT |
| one_rule_every_map | ds_fixed_sun_and_biomes, offline: T_DIRECT_SUN, offline: C_no_biome_input, offline: C_no_condition_lengthens |
| switches_off_cleanly | ds_settings_switches, offline: C_settings_defaults |
| whole_camp_under_the_mountain | ds_mountain_camp_and_light |
