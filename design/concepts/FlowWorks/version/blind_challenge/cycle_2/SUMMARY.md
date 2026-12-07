# FlowWorks 0.2.0 blind challenge, cycle 2 (judge-1796608921)

## Start time
2026-12-07T02:06Z (UTC), before any input was opened.

## Changed files to bars
`git diff --name-only ef42887e5d origin/main` (blind_challenge excluded): 30 files [measured]. No locked file changed
(tree.json, sheet.md, scenes.json, plan.md not in the list) [measured]. Mod-code and test files map to bars by their inputs:

| changed file | bars whose inputs it touches |
|---|---|
| `Source/Machinery/Building_RM_Fountain.cs` | fountain_runs_and_returns, fountain_liquid_reads_by_motion, set_liquid_per_tank_and_outlet (a fountain's feed) |
| `Source/Machinery/RM_FountainLoopMath.cs` | fountain_runs_and_returns, fountain_liquid_reads_by_motion (LookSupplyRatio) |
| `Source/Machinery/RM_LiquidPickerMath.cs` | set_liquid_per_tank_and_outlet, monitor_opens_network_panel |
| `Source/Machinery/RM_MachinerySettings.cs` | feature_switches_plain_by_conditions, works_on_approved_footprints (the grade's name), every machinery switch |
| `Source/Sheet/RM_RainCollectMath.cs` | rain_fills_open_moat_and_tank |
| `Source/SelfTest/{FountainLook,FountainLoop,LineReadout,LiquidPicker,ModName,RainCollect,SettingsReset,WorksFootprint}Checks.cs` | the deciders of the bars above, and mod_named_earth_and_water (ModNameChecks) |
| `northstar/concept_scenes.py`, `northstar/selftest_fountain_loop_scene.py` | the live scenes of the fountain bars |
| `review_map_coverage.py` | the walk map's stations (no bar's logic) |
| `Assemblies/RimMandrakeFlowWorks.dll` (+ `.srchash`) | every bar whose code is C# |
| `version/test_table.json`, `stage_record.json`, `run_spend.jsonl`, `evidence/red_seen.json`, journal, ledger | records (read in lane 2 only) |

Lane-1 scope: the 28 bars of the brief; the changed kernels (fountain loop, liquid picker, rain collect) get the most
cases, plus the fountain look, pool intake and pump rate kernels and the one offline bar.

## Lane 1
Committed before any lane-2 input was opened. `python3 lane1/run_lane1.py` (rows in `lane1/lane1_rows.jsonl`):
**39 PASS, 0 FAIL, 1 INFO, 27 UNSETTLED** of 67 rows [measured].
- The offline bar `mod_named_earth_and_water`: About.xml name, the main Mod subclass's SettingsCategory and the committed
  DLL's string heap all read "FlowWorks: Earth & Water" (N_ABOUT_NAME, N_SETTINGS_HEAD, N_DLL_CARRIES_NAME PASS).
  INFO N_OTHER_SETTINGS_ENTRIES: the assembly has a second Mod subclass, RiverSteamMod, which makes a second
  Mod Settings entry "FlowWorks: Water effects".
- Kernels (C#, 7 files + their dependencies): fountain jet rises with supply and never passes the set head (swept 0-6
  cells), the loop conserves volume exactly over 240 000 seeded cycles, a frozen cycle moves nothing; motion profiles per
  liquid, render modes swept; tanks never mix (80 000 seeded fills), set outlets give their choice or wait, a fountain
  never takes an unchosen fuel; the panel needs a monitor and sums stock exactly; rain fills cuts and tanks to the brim
  and never past it, black rain counts, roofs and non-water tanks take none; the intake draws only with a pump, liquid
  and lift and says why; the refurbished station out-rates and out-lifts the small pump and pays a due pulse first.
- Switches: the 11 switches of 0.2.0's features are default on, saved default on, and checkboxes; no label names a biome.
- 27 `not_kernel` rows: each in-scope bar's game-side half (drawn looks, UI, jobs, live maps, raids, reload) is owed to
  Stage 6.
- Harness repairs made before the rows were recorded (my own test, not the mod): the settings-title regex did not allow a
  comment before `return`; a switch's save key may differ from its field (canalFilmEnabled saves as `sheetCanalFilm`);
  "scald" as a verb in a label is not a biome; RM_StockMath.cs is a kernel dependency.

## Lane 2 reruns
(pending)

## Planted
(pending)

## Faults
(pending)

## Fixes
(pending)

## Steward's decisions enacted
(pending)

## Tests edited
(pending)

## Unsettled
(pending)

## Exit
offline_bars: {mod_named_earth_and_water: red}
problems_open: 0
exit_met: false

## Owed
(pending)
