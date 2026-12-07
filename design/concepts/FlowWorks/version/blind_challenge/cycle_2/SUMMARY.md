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
`lane2/rerun_offline.py` (recorded commands). Started with T_MOD_NAME_OFFLINE (the offline bar's decider) and
T_DIG_TIME_ARITHMETIC (no command: specified, not built). Rows in `lane2/reruns.jsonl`: T_MOD_NAME_OFFLINE **PASS**,
matching its record (2 cases, 380 s) [measured]; T_DIG_TIME_ARITHMETIC UNRUN, as recorded. No other
rerun was started: the Conductor's pipe stop (act ct_000746) came first.

## Planted
Not run: stopped (act ct_000746) before the planted-fault loop.

## Faults
Three Problems, all `against: mod`, all PENDING (`lane2/faults.json`; mod ledger events in
`ledger/JUDGE.judge-1796608921.jsonl`). Found by reading the callers of the kernels lane 1 passed:
- `RIMMANDRAKE_CHARGE_FOUNTAIN_DRAW_TO_PUMP_RATE` (bigger_pump_serves_more, fountain_runs_and_returns): the fountain draws
  1000 dL per working pump each cycle and charges no pump's rate ledger, so one small pump feeds any number of fountains.
- `RIMMANDRAKE_ADD_OUTFLOW_HOSE_LIQUID_CHOICE` (set_liquid_per_tank_and_outlet, miss_of 1): the bar and the scope page name
  the outflow hose, but no hose end carries a chosen liquid.
- `RIMMANDRAKE_LIST_FOUNTAIN_ENDS_ON_NETWORK_PANEL` (monitor_opens_network_panel, miss_of 1): the panel lists no fountain
  (or hose) end and cannot change a fountain's choice.
Polish: none filed. INFO kept from lane 1: a second Mod Settings entry "FlowWorks: Water effects" (RiverSteamMod).

## Fixes
None: stopped (act ct_000746) before any fix was started.

## Steward's decisions enacted
The sealed decision (2026-12-06 5:53 PM PST): "No second blind round ... the only thing owed is the steward's one fresh
read of the four mod fixes of this cycle". It gives this judge nothing to enact; it says this round should not have opened,
and the Conductor's stop order of 6:21 PM PST (act ct_000746: "blind cycle 2, which my advance opened by mistake") agrees.

## Tests edited
None (`tests_edited.json` is empty).

## Unsettled
The 27 `not_kernel` lane-1 rows (Stage 6). The three Problems above, unfixed.

## Exit
offline_bars: {mod_named_earth_and_water: green}
problems_open: 3
exit_met: false

## Owed
Stopped by the Conductor (act ct_000746) because this round was opened by mistake. If the round is resumed: the reruns of
the changed deciders, the planted faults, and the three fixes (red first). If the owner passes the round on his word, the
three Problems still stand against the mod and should go to its next builder (they are real bar gaps, not test faults).
