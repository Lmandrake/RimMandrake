# FlowWorks 0.2.0 blind challenge, cycle 1

Judge run judge-1796584913 (ledger writer JUDGE.judge-1796584913), item RIMMANDRAKE_JUDGE_FLOWWORKS_BLIND_CYCLE_ONE_TESTS_FIRST.
Judged on origin/main b67faa605e (synced 2026-12-06T19:24Z).

## Start time
2026-12-06T19:24:12Z (UTC), written before any input was opened.

## Lane 1
Recorded 2026-12-06 19:33Z, blind (inputs: record.json inventory rows, tree.json, VERSION.json, bars.md, settings source,
Defs, About.xml, the shipped DLL, and the 0.2.0 kernels; I also read two game-side lines while chasing a word hit:
RM_MachinerySettings.cs:270-276 and RM_LiquidWorksRuins.cs:255-275, neither on the closed list).
`python3 lane1/run_lane1.py`: 44 rows [measured]: 27 PASS, 1 INFO, 2 FAIL, 14 UNSETTLED.
- Offline bar `mod_named_earth_and_water`: 4 rows PASS (About.xml name, the main settings title, the title in the
  shipped DLL, the DLL's srchash against the sources); 1 INFO: the same DLL adds a second settings entry
  "FlowWorks: Water effects" (RiverSteamMod), a design matter, not this bar.
- FAIL `L1_RAIN_TANK_NO_BANK` (rain_fills_open_moat_and_tank): a full tank banks the rain it cannot hold and pours it in
  when next emptied (1 tick of rain adds 100 dL). Ledger finding RIMMANDRAKE_FIX_FLOWWORKS_RAIN_TANK_BANKS_SPILLED_RAIN.
- FAIL `L1_WORKS_REFURBISHED_NAME` (works_on_approved_footprints): the settings tooltip says "kludged or repaired works".
  Ledger finding RIMMANDRAKE_RENAME_FLOWWORKS_SETTINGS_TIP_REPAIRED_REFURBISHED.
- UNSETTLED to read in lane 2: `L1_PICKER_UNSET_FOUNTAIN` (can an unset fountain draw fuel), `L1_FOUNTAIN_FROZEN_COMPOSITE`
  (does a frozen fed fountain look Dry), `L1_WORKS_REFURBISHED_CODE_STRINGS`; 11 `not_kernel` rows for Stage-6 bars.

## Lane 2 reruns
`lane2/rerun_offline.py` with the recorded commands [measured]: 13 rerun before the fixes (`lane2/reruns.jsonl`), 12 PASS
matching their recorded PASS, 1 UNRUN as recorded (`T_DIG_TIME_ARITHMETIC`: specified, not built; it decides no offline bar).
The offline bar's decider `T_MOD_NAME_OFFLINE` PASS. After the fixes (`lane2/reruns_after_fix.jsonl`): the 8 deciders whose
test file or kernel the fixes touch, all PASS (T_MOD_NAME, T_RAIN_COLLECT, T_WORKS_FOOTPRINT, T_FOUNTAIN_LOOK, T_FOUNTAIN_LOOP,
T_LIQUID_PICKER, T_CONVERSION, T_SETTINGS_SWEEP). `rerun_relation.py` also relates about 40 other offline suites to the fix by
whole file only (they name a type in a changed file and anchor in none); they were not rerun here.
Lane 1 after the fixes (`lane2/lane1_rows_after_fix.jsonl`): 32 PASS, 1 INFO, 11 UNSETTLED (all `not_kernel`, Stage 6), 0 FAIL
[measured]. For this rerun the three lane-1 questions that lane 2 settled became deciding rows (lane1_rows.jsonl stays as
recorded): L1_PICKER_UNSET_FOUNTAIN and L1_FOUNTAIN_FROZEN_COMPOSITE now run the caller's composite and read that
Building_RM_Fountain calls it; L1_WORKS_REFURBISHED_CODE_STRINGS drops the literals read as not player text (proof output,
the kernel's check word, a defName suffix, a ladder square "repaired").

## Planted
14 faults (`lane2/planted_faults.json`, `lane2/planted_results.jsonl`, tree clean after) [measured]: 9 kernel or
metadata faults, 5 in game-side callers and settings. Caught 10 of 14: 8 by their deciders, 2 by lane 1 only.
- `PF_NAME_SETTINGS_EARLY_RETURN` survived the offline bar's decider (caught by lane 1): a check Problem, repaired; the
  repaired check catches it (`lane2/check_repair_plant.jsonl`).
- `PF_RAIN_ROOF_IGNORED` (lane 1 only): equivalent at behaviour level, because FillTankUnits checks the roof twice; no Problem.
- 4 caller faults survived every offline decider (`PG_FOUNTAIN_NEVER_SPRAYS`, `PG_FOUNTAIN_IGNORES_CHOICE`,
  `PG_RAIN_TANK_UNDER_ROOF`, `PG_INTAKE_LIFT_TRIPLED`): their bars prove at Stage 6, and the live scenes
  (sc_fountain_loop, sc_two_liquids_one_network, sc_rain_fills_moat, sc_pool_intake_lift) are what reads a caller.

## Faults
5 Problems, 0 Polish (`lane2/faults.json`), each also a ledger finding of JUDGE.judge-1796584913:
- RIMMANDRAKE_FIX_FLOWWORKS_RAIN_TANK_BANKS_SPILLED_RAIN (mod, rain_fills_open_moat_and_tank): FIXED 6609283735.
- RIMMANDRAKE_RENAME_FLOWWORKS_SETTINGS_TIP_REPAIRED_REFURBISHED (mod, works_on_approved_footprints): FIXED 6609283735.
- RIMMANDRAKE_FIX_FLOWWORKS_FROZEN_FED_FOUNTAIN_DRAWS_DRY (mod, fountain_liquid_reads_by_motion): FIXED 6609283735.
- RIMMANDRAKE_FIX_FLOWWORKS_UNSET_FOUNTAIN_DRAWS_FUEL (mod, set_liquid_per_tank_and_outlet): FIXED 6609283735.
- RIMMANDRAKE_REPAIR_FLOWWORKS_MODNAME_CHECK_EARLY_RETURN (check, mod_named_earth_and_water): FIXED 4c5cbc825f.

## Fixes
Red first (`lane2/fixes.jsonl`; raw runs in `lane2/fix_red_runs.jsonl` and `lane2/fix_green_runs.jsonl`):
9e4803e877 adds the four cases and two pure kernel helpers (red there, rc 1 each); 4c5cbc825f repairs the ModName check;
6609283735 fixes the mod (RM_RainCollectMath.cs, RM_MachinerySettings.cs, Building_RM_Fountain.cs, the DLL); b7a6a01afd
makes the fuel case fail rather than throw. Green at the fix: rc 0 each. Red-seen recorded for the five edited deciders
(version/evidence/red_seen.json, 95c69e6812). The fresh reader of the mod fix is owed (the steward's read, `lane2/fix_reviews.jsonl`).

## Steward's decisions enacted
Opened after lane 1 landed (61f423296): no Conductor decisions for this cycle; the standing default held.

## Tests edited
`tests_edited.json`: five SelfTest files, each by addition or a stricter check, none weakened: RainCollectChecks.cs,
WorksFootprintChecks.cs, FountainLookChecks.cs, LiquidPickerChecks.cs, ModNameChecks.cs.

## Unsettled
Stage-6 bars left to the live scenes (lane 1 `not_kernel` rows): inv_dig_depth, canal_reads_as_dug, inv_looks,
walk_moat_season, pipe_follows_pit_floor_and_wall, canal_film_crops_drink, pour_spreads_inspect_tells,
dig_fill_repair_in_one_place, pit_depth_reads_beside_pawn, drawbridge_clean_shores_and_looks, deployed_reel_hides_feed,
monitor_opens_network_panel (the window), feature_switches_plain_by_conditions (every switch off on an old save),
raiders_find_their_own_way (raid scenes paused). `L1_WORKS_REFURBISHED_CODE_STRINGS` settled in lane 2: the remaining
"repaired" literals are defName suffixes and proof output, not player text. The fountain's ice look (a pale square) is art for
the live look, not judged here.

## Exit
offline_bars: {mod_named_earth_and_water: green}
problems_open: 0
exit_met: true


## Verification of findings claimed fixed
57 findings from `maturation_dispatch.py judge-verify FlowWorks`, all ruled finding.verified at 2ad111233c on their claim
tests (`lane2/verify_runs.jsonl`, `lane2/verify_coat_planted.jsonl`); live parts of claims were not rerun. Two checks
were red at 770a2a872f and were repaired at 2ad111233c, each shown PASS on the build and FAIL on a plant
(`lane2/verify_check_repairs.jsonl`): the PipePoleGravship_P8 pin now follows GimmeSomeSlack 0.4.0's
SpanIsPhysicallyUp, and review_map_coverage.py places the 25 items added after the review map froze.
## Owed
- The steward's fresh read of each mod fix (`lane2/fix_reviews.jsonl`, one row per fault). The beside-run read
  (`fresh_reader.py read --fix 6609283735`, decision
  /mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/660928373511a13c18f0a99346aa304fe78521bf/02f1582f7d5446e98abacf96a9bf5b2b.json)
  passed RM_LiquidPickerMath.cs, named a test gap in RM_FountainLoopMath.cs, and fixed three files at 0a0d3fb8fa with
  their tests: Building_RM_Fountain.cs (a switch of liquid pours the new liquid as overflow), RM_RainCollectMath.cs (a
  fractional remainder kept after the take fills the last room), RM_MachinerySettings.cs (the picker-off tip omits that
  fountains exclude fuel). That read and its repair end the beside-run read; the steward reads 0a0d3fb8fa as a reader's fix.
- The 4 surviving caller plants name what the Stage-6 scenes must read.
