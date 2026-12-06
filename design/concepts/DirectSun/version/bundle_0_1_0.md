# DirectSun 0.1.0: the one bundle

Item `RIMMANDRAKE_PREPARE_DIRECTSUN_BY_HAND_SO_THAT_IT_CAN_ADVANCE`. Written 2026-12-05, about 6:45 PM PST, by a BENCH
helper that did not write DirectSun's code. Each open ledger item whose id or title names Direct Sun, the shade grid,
the sun dash or SunAndShade (48 items, read with `model.replay`, plus `RIMMANDRAKE_COUNT_CANOPY_ON_HELD_FEVER_WOOD_AND_CONTAGION`) was read against the code of now. The kept tickets go
to one worker, in the order below.

Count: **5 KEEP**, **0 DROP**, **1 corrected** (the sun dash ticket's home: `mod:Contagion` became `mod:DirectSun`),
**1 new** (`RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY`, pipeline work, not this bundle's), and the rest are not
DirectSun 0.1.0 work (the last section).

The pages beside this list:

- `readiness.md`: each pipeline component from here to his walk, with the open pipeline tickets on its path.
- `../code_home.json`: the seven folders that hold DirectSun's code. `mod_built.py`, `maturation.game_build`,
  `rerun_relation.py` and `small_list.py` read the mod there.
- `replay/replay_directsun.py` and `replay/reading.json`: what one fix sends back (measured with the real
  `rerun_relation.py`).

## Two rules for every step

- **A new file goes into `code_home.json` in the same commit.** A file that the step adds under a home with an `only`
  list (CreatureBehaviors, EnvironmentalHazards, SolarMirrors, LongShade and the three air-heat homes) is outside the
  mod until its path is in `only`. `mod_built.py` does not see it, and no check reruns for a change to it. This holds
  for the mountain layer, the light share, their readouts and `live_direct_sun_scenes.py` (a script at the root of
  `src/RimMandrake/CreatureBehaviors/`, which `only` does not list today).
- **Each check declares its parts, never the mod.** A row of `test_table.json` names its scene module and the C# files
  or types that it reads (the form of `KEYS` in `replay/replay_directsun.py`). Today every planned check reads the six
  hub files (`RM_MapComponent_ShadeGrid.cs`, `RM_SunHeatMath.cs`, `RM_SunHeatPatches.cs`, `RM_PlanetSunGeometry.cs`,
  `RM_SunHeatExtension.cs`, `RM_CreatureBehaviorsMod.cs`), so a fix in any of them sends back 29 of 29 checks. So
  every hub fix lands before the counted pass (steps 2 and 3).

## The order for one worker

The order follows the plan (`../plan.md` section "order") and the report cards: the instruments, the build, the
offline tests, then the live plan. Steps that change the same files are one run.

| step | tickets (KEEP) | what changes | files |
|---|---|---|---|
| 1 | none (plan order 1) | The offline instruments first: the fake-map cases `C_mountain_fake_map` and `C_band_rebuild_equal`, and `C_light_share`. The harness compiles the shipped C# against a fake game (`../plan.md` section "offline simulation"). Each case is red on a planted fault before the code that passes it. Record each red run with `maturation.py red-seen`. | new offline harness and cases under `src/RimMandrake/CreatureBehaviors/` (add each to `code_home.json` `only`) |
| 2 | `RIMMANDRAKE_SWITCH_OFF_DECOY_TARP_UNTIL_NEXT_VERSION`, `RIMMANDRAKE_SWITCH_OFF_SMOKE_HAZE_SHADOWS_STAY_GEOMETRY` | The settings hub, in one change: the two switch-offs (both acceptance tests still red on 2026-12-05), the two new rows and the three tuning rows (rule `R_new_rows`), with `C_settings_defaults` and `C_no_condition_lengthens` red first. The settings file is a hub: a later fix there sends back 29 of 29 checks. | `src/RimMandrake/CreatureBehaviors/Source/RM_CreatureBehaviorsMod.cs`, `src/RimMandrake/CreatureBehaviors/Source/RM_MapComponent_ShadeGrid.cs` (the haze multiplier in `Recompute`) |
| 3 | `RIMMANDRAKE_SPREAD_SHADE_GRID_RECOMPUTE_OVER_ITS_INTERVAL`, `RIMMANDRAKE_FIX_SUNDASH_READ_WEATHER_COVER_HEAT_ALREADY_DOES` | The shade grid hub and the dash. Spread `Recompute` over its interval (still one tick every 2000 ticks, read 2026-12-05). Its acceptance test needs a game (`jawa/map_comp_timing`, max call under 50 ms): record it UNRUN with its command, and run it in the live pass. Its offline half: the band rebuild compared cell by cell (`C_band_rebuild_equal`) also covers a spread recompute. The dash: `RM_ShadeHop.cs` line 139 still computes the exposure as `WithCover(1f, ...)` with no `SunFactor`. Read the same weather-scaled exposure as `ExposureFor`. One rule for every weather, no Contagion exception. Contagion is held, so the dash's scene stages a weather with a low `sunExposureFactor` on an unheld map. Land both, and the mountain layer of step 4, before any counted live row. | `src/RimMandrake/CreatureBehaviors/Source/RM_MapComponent_ShadeGrid.cs`, `src/RimMandrake/CreatureBehaviors/Source/RM_ShadeHop.cs` |
| 4 | none (plan items 1 and 3) | The mountain layer (bars `mountain_long_shadow`, `mountain_band_drawn`) joins the cast shade by max, then the drawing and the cause word 'mountain shade'. A layer file inside the grid is a hub change: it lands before the counted pass. | the grid, new layer files (into `code_home.json`), `RM_ShadeOverlay.cs` |
| 5 | none (plan items 2 and 3) | The light share (bar `shade_takes_light`): one patch where a plant reads its growth light and one where a panel reads its output (`RM_InsolationPatch.cs`, Solar Mirrors, already a home). The glow grid is never written. The inspect lines of a shaded plant and panel. Measured: a fix in the panel's light share sends back 8 checks; a fix in a crown file sends back 9. | new light-share files (into `code_home.json`), `src/RimMandrake/SolarMirrors/Source/RM_InsolationPatch.cs` |
| 6 | `RIMMANDRAKE_SCRIPT_DIRECT_SUN_SCENES_EACH_WITH_ITS_FOIL` | The scenes' entry points in `src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py` (17 scenes of `../scenes.json` have none today; 16 at filing). Each scene keeps its foil. Each module keeps a module-level modcheck `suite` whose chains are its rows' entries: the Stage 6 certificate's empty-game adapter reads a file only through such a suite. No scene stages a raid (`raid_pause.py`: paused). No scene stages held Stillsand content (its skeleton is read from the def only). | `live_direct_sun_scenes.py` (into `code_home.json`), `../scenes.json`, `test_table.json` |
| 7 | none | `live_plan.md`: the matrix of locked bars against scenarios, the smallest dense set, and each scenario's PASS and FAIL readings written before the run. `live_plan.py draft DirectSun`, then `live_plan.py check DirectSun` and `report_cards.py live-gate DirectSun`. | `design/concepts/DirectSun/version/live_plan.md` |
| 8 | none | The Stage 3 card: a census run that did not write the code writes `build_state.md`, one row per locked bar. `mod_built.py check DirectSun` reads BUILT. The DLL of each home with a csproj is built and carries its `.srchash` (CreatureBehaviors, EnvironmentalHazards, SolarMirrors and the others that the change touches). | `design/concepts/DirectSun/version/build_state.md`, the DLLs and `.srchash` |
| 9 | none | The live pass, once, with no change to the mod inside it. The first in-game visit makes the early-look keeper save with its grid key (`Early look: 0.1.0` is in `../plan.md`). The small list needs Solar Mirrors installed in the game's Mods folder: SteveDesktop's game lacks it today (`small_list.py check --mod DirectSun` reads FAIL "missing mandrake_rm_solarmirrors"). The fixes of the pass are one batch after it. | none |
| 10 | (`DIRECT_SUN_LIVE_VERIFY_ANGLE_NOT_BIOME`, NOT ON PATH) | At his walk: L2 of that ticket is his tuning sitting. The walk of 0.1.0 can take it. | `design/concepts/DirectSun/version/walk_stage.json` |

## Measured at the preflight (2026-12-05, Stage 2)

`version/test_table.json` (made by `make_test_table.py` beside it) holds the 37 locked bars on 36 tests. The preflight
(`src/RimMandrake/rimflow/preflight.py run DirectSun --write`) routes every refusal to Stage 3: 23 tests not written
yet (5 C# cases of steps 1 and 2, named by their check id in `Program.cs`; 18 rows of `live_direct_sun_scenes.py` of
step 6), and each built row that runs `selftest_sun_heat.py` and reads red in that run (`T_SUN_HEAT`, `C_cast_length`,
`C_no_biome_input`).

Those three rows read red only when one case of the suite fails: "tree crowns: a 275x275 raster at Greentide density
takes at most 15 ms" (`Program.cs` line 1286, a wall-clock bar of the tree-crown spec, T5). `selftest_sun_heat.py
--require` exits 1 when any case fails, so a row whose own case passes reads red too. On SteveDesktop on 2026-12-05 the
case read 23.13, 15.12, 21.44, 19.13, 21.03, 18.74 and 22.20 ms in 7 of 13 runs, and under 15 ms in the other 6. Step 1 makes the
suite green before any counted row. A looser bar is the Conductor's act; a measure that is not wall clock (an operation
count) keeps the bar's meaning.

## NOT ON PATH (stay open; no 0.1.0 work)

| item | reading |
|---|---|
| `DIRECT_SUN_LIVE_VERIFY_ANGLE_NOT_BIOME` | L1 passed. L2 is his tuning sitting. Noted on the ticket 2026-12-05. |
| `SUNSHADE_MIGRATE_MOVE_NOT_CHANGE` | Blocked on his decision (where Direct Sun ships). Its block now also says that the move waits until 0.1.0 passes: a move during the build breaks `code_home.json`. |
| `SUNSHADE_DEPLOY_RIDES_THE_SAME_TRUCK` | Blocked on `SUNSHADE_MIGRATE_MOVE_NOT_CHANGE`. |
| `DECOY_SHADE_TARP_1` | The tarp is next version and switched off (step 2). |
| `SHADE_LESSONS_BUILD_WATCH_THE_HERD_CROSS` | Built. Its live reading is a DirectSun scene of step 6 (the shade lessons are a DirectSun component in EnvironmentalHazards). |
| `RIMMANDRAKE_TRY_RENDERED_CROWN_SHADOW_ON_ONE_GIANT_TREE` | His trial. The band changes nothing for trees (`../plan.md` risks). |
| `RIMMANDRAKE_STRIP_HELD_BIOMES_LEGACY_SUN_FIELDS_AT_LIFT` | Held biomes, at their lift. |
| `CONTAGION_SUNDASH_DECIDE_UNDER_THE_BLOOM`, `RIMMANDRAKE_BUILD_CONTAGION_BURN_REFUGE_READS_SHARED_SHADE`, `RIMMANDRAKE_BUILD_CONTAGION_PREBURN_DIVE_NATIVES_LEAVE_FIRST`, `RIMMANDRAKE_COUNT_CANOPY_ON_HELD_FEVER_WOOD_AND_CONTAGION` | Contagion and Fever Wood are held. The dash rule of step 3 makes the Bloom question moot for DirectSun; the Contagion design call stays with Contagion. |
| `MIRROR_BEAM_SUN_POLICY_1`, `STILLSAND_LOOMMA_SUNSTRUCK_SHADE_1` | Stillsand, held. |
| The `LONGSHADE_*`, `LONG_SHADE_FIRST_SCRIPT_1`, `SHIPFALL_SWITCH_ENFORCE_LIGHTS_LEFT_ON`, `TRUFFLEMOLE_TEXTURE_FIX_SWB_BINDING` items | Long Shade's own content. DirectSun's two Long Shade defs (`RM_LongShadeMast.xml`, `RM_LureAwning.xml`) are not in them. |
| `SOLAR_MIRRORS_BUILD_1`, `GREENTIDE_MECHANICS_2` | Those mods' own work. DirectSun's parts there are named in `code_home.json`. |
| `RIMMANDRAKE_SWITCH_ON_DIRECTSUN_WHEN_READINESS_READS_READY` | The Conductor's act. The two switch-offs, the dash and the script ticket are blocked on it and start when it closes. |

## The items that match the words but are not DirectSun work

`ISHKO_LANDMARKS_CORRECT_DOCTRINE_NOT_GEOLOGY`, `MOUNTAINS_REDRAW_BIG_NOT_LITTLE_PICS`, `MOVING_DUNES_BUILD_1`,
`RAWSHADE_BUILD_SKIRT_COMES_DOWN`, `RIMMANDRAKE_CONVERT_ROT_MAT_TO_CONDITIONS_AND_SUN_DEATH`,
`RIMMANDRAKE_MERGE_TWICE_GIVEN_FIELDS_THRANNAGOURD_KELLDRAGON`, `SWB_INVENTED_MIGRATE_TWENTY_LEFT`,
`TOGRUTA_SKIN_FIX_TWO_TONE_BY_ACCIDENT`, `WEBWORK_FELLED_NOON_RITE_1`, `WEB_SIEGE_DESIGN_SPIDERS_BRING_SHADE`,
`RIMMANDRAKE_CONDUCTOR_SWITCH_ON_WRECKEDMACHINES_FLOWWORKS_AND`.
