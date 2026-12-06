# Pyrelands 0.3.0 — blind challenge cycle 1

## Start time
2026-12-06T21:39:49Z (UTC), before any input was opened.

## Lane 1
Recorded blind at 2026-12-06 ~22:20Z (UTC), from the bars (tree.json, sheet.md, plan.md, VERSION.json, bars.md, the in-scope
inventory words of record.json), the settings as shipped and the Defs/Patches/Textures/Languages, before any builder test or
code beyond the named kernels. 53 rows [measured]: 36 PASS, 1 FAIL, 14 UNSETTLED (13 not_kernel rows owed to Stage 6, 1 sweep
row D_ROSTER_ULLAI_OFF), 2 INFO. Run: `python3 lane1/run_lane1.py` (exit 1 while the FAIL stands).
After the fixes, `lane2/lane1_rows_after_fix.jsonl` (`run_lane1.py --lane2`): 53 rows, 39 PASS, 0 FAIL, 12 UNSETTLED (all
not_kernel, each naming only Stage 6 bars), 2 INFO [measured]. Three edits after the blind record, each shown both ways:
- D_SWITCH_LIST's matcher keyed on field names; it now reads the checkbox whose label names ash fall, cinderfall and black
  rain: FAIL on the parent's RM_PyrelandsMod.cs, PASS on the fix.
- D_ROSTER_ULLAI_OFF settled in lane 2 by the game-side top-up it named: GenStep_PyrelandsFireCast's BalanceGrazers adds
  ashwallow groups while grazers <= big predators (up to 10 groups of 3), never reading the Ullai switch: FAIL with that call
  removed, PASS on the build (`lane2/check_repairs.jsonl`). The live census stays with NK_POPULATIONS_MAP.
- NK_SETTINGS_ALL_OFF_RUNS names an offline bar, so lane 2 settles it by the instrument the row named, the read of each
  switch's read site (T_SETTINGS_SWEEP_OFFLINE facts read, gated, entry_gated, job_ends_off): FAIL with PF_GATE_IGNORES_MASTER
  planted, PASS on the real build (`lane2/check_repairs.jsonl`). The in-game "runs clean" read stays with sc_walk's gate-off step.
The two INFO rows resolved in lane 2: ApplySettings clamps watered >= dry at startup and map load (the load path is
covered); the smoke dose has no shipped caller (Polish, below).
- FAIL `D_SWITCH_LIST` (mechanics_switch_plain_no_biome): the bar names "the three weathers" among the kept mechanics with a
  plain on/off; no setting takes ash fall, cinderfall or black rain off the weather rolls (smokeWeatherEnabled is the smoke;
  blackRainDousingEnabled changes dousing only; ambientAsh is ash drift). Lane 2 reads whether the bar means another switch.
- INFO `K_ASH_UNCLAMPED_PAIR`: the watered >= dry clamp lives only in the settings screen; the load path and reader are lane 2.
- INFO `K_SMOKE_HARM_IS_IGNITIONS`: RM_FireEcoKernel still carries a Pyrelands smoke dose; lane 2 reads its callers.
- NOTE in `K_SCAR_EDGE_WIND`: the Ignition declaration reads 0 deg = +x; this kernel reads 0 deg = +z; lane 2 reads callers.

## Lane 2 reruns
- `lane2/reruns.jsonl`: 37 of the 38 offline tests plus the record decider RECORD_ART_SHEET, before any change [measured]:
  37 of 37 match their recorded result and last line. T_ROUND6_GAPS is FAIL, as recorded (it decides no offline bar).
  Not rerun: T_BURN_LANES (recorded 383 s; its inputs are kernels no fix touched).
- Every decider of the three offline bars is PASS: T_SETTINGS_SWEEP_OFFLINE, T_SETTINGS_SCREENS, T_SITE (inv_settings_gate);
  RECORD_ART_SHEET, T_DEFS_OFFLINE (inv_art_and_text); T_CONDITIONS_NOT_BIOME_OFFLINE, T_SETTINGS_SWEEP_OFFLINE,
  T_SETTINGS_SCREENS (mechanics_switch_plain_no_biome).
- After the fixes: `rerun_relation.py --old ac223e9024` named 22 touched offline checks; `lane2/reruns_after_fix.jsonl`:
  21 PASS, T_ROUND6_GAPS FAIL as recorded [measured]. The three "DIFF" lines are more mutants red (49 and 17) and the new test.

## Planted
`lane2/planted_faults.json`: 20 faults, `lane2/plant_faults.py` (restores on SIGTERM/SIGINT/SIGHUP). Baseline: every suite
green, lane 1 no FAIL. 16 of 20 caught on the first pass [measured]; after the check repair, 17 of 20.
- Survived and repaired: PF_CALLER_SKIES_SWITCH_NO_EFFECT (the new switch read but without effect): caught by
  T_SETTINGS_SWEEP_OFFLINE's new fact three_skies (Problem against the check, FIXED e0c169ec9a1).
- Survived, Polish: PF_ART_HEAT_IMMUNITY_INVERTED (bar furnacebeast_warms, out of this round; a Stage 6 scene decides it),
  PF_CALLER_WARNING_UPWIND (bar burn_comes_from_upwind proves at Stage 6; the shipped code is right),
  PF_DIG_IGNORES_SWITCH (near-equivalent: the designator's Visible and the job giver still read the switch).
- Last row `{"tree_clean_after": true}`.

## Faults
`lane2/faults.json`: 3 Problems, all FIXED; 3 Polish.
- RIMMANDRAKE_ADD_PYRE_SWITCH_FOR_THREE_WEATHERS (Problem, mod, mechanics_switch_plain_no_biome): the bar names "the three
  weathers" among the kept mechanics with a plain on/off; no switch existed. Also the fire-clock label named the biome.
- RIMMANDRAKE_FIX_PYRE_FRONT_LINE_READS_IGNITION_BEARING (Problem, mod, inv_burn_line_fire_clock / fire_catches_and_runs):
  PyrelandsFireFront.IgniteLine gave Ignition's bearing (0 = +x, counter-clockwise) to AcrossWind/FrontLine (0 = +z,
  clockwise). A scheduled front lay at cos(2b) to the wind: ALONG it at the Pyrelands' prevailing bearing 0.
- RIMMANDRAKE_PIN_PYRE_THREE_SKIES_WRITTEN_WEIGHT (Problem, check): see Planted.
- Polish: RIMMANDRAKE_NOTE_PYRE_HEAT_IMMUNITY_UNCHECKED_OFFLINE, RIMMANDRAKE_NOTE_PYRE_WARNING_DIRECTION_UNCHECKED_OFFLINE,
  RIMMANDRAKE_PRUNE_PYRE_DEAD_KERNEL_WIND_AND_SMOKE (one line on version/polish.md).

## Fixes
`lane2/fixes.jsonl`, each red then green, each command rerunnable (`lane2/red_green.py` exports the tree at a sha):
- ad3a7ae21a3 (mod, unit rm-detached-bench-rimmandrake-judge-pyrelands-blind-cycle-1796593109): the two mod Problems.
  Red on the parent ac223e9024: T_FRONT_ACROSS_WIND_OFFLINE rc 1 (60 of 72 bearings off-across), T_CONDITIONS_NOT_BIOME_OFFLINE
  rc 1; green on ad3a7ae21a3, rc 0 both. New setting `threeSkiesEnabled` (default on, its own switch like sand shovelling, in
  the Ash field group beside ash drift): ApplySettings writes the three skies' XML weight, or 0 when off. FireEcologyHook.dll
  rebuilt (winbuild, not deployed).
- e0c169ec9a1 (check repair): T_SETTINGS_SWEEP_OFFLINE fact three_skies, rc 1 on the plant, rc 0 on the real build.
- The mod fix owes its one fresh reader (`fresh_reader.py read --fix ad3a7ae21a3 ...`; `lane2/fix_reviews.jsonl` is the steward's).

## Steward's decisions enacted
None. The sealed file holds six 2026-11-16/17 hold, release, re-pin and bar-added lines of the 0.1.0 era; each is already
carried out on main and none acts on this cycle.

## Tests edited
`tests_edited.json`: T_CONDITIONS_NOT_BIOME_OFFLINE (switch list extended to the bar's own list, 3 mutants added),
T_SETTINGS_SWEEP_OFFLINE (MASTER_LEAVES names the new own switch; a mutant anchor follows the new label; new fact three_skies
and 2 mutants), new T_FRONT_ACROSS_WIND_OFFLINE, preflight_pyrelands.py DEFAULTS (the new setting). Nothing removed or weakened.
Red-seen recorded for T_CONDITIONS_NOT_BIOME_OFFLINE and T_SETTINGS_SWEEP_OFFLINE (version/evidence/red_seen.json).

## Unsettled
12 not_kernel rows after the fixes, each owed to Stage 6 (bars proving at 6 or later): populations (the live census),
walk season, ruins, weather looks, fire catches, smoke chokes, grass under ash, burn from upwind, one ash one lung, hawk
letter live, ash field live, burn clock declared.

## Exit
offline_bars: {inv_settings_gate: green, inv_art_and_text: green, mechanics_switch_plain_no_biome: green}
problems_open: 0
exit_met: true

## Owed
- One fresh reader of the mod fix ad3a7ae21a3 (PyrelandsFireFront.cs, RM_PyrelandsMod.cs, PyrelandsAshField.cs).
- The live scenes of the touched Stage 6 bars (the relation lists them) on the next in-game visit.
- Pipeline, not filed again: the publish door tied rimflow/selftest_control.py (red on main: a pipe-verb timing bar under
  machine load) to Utils/selftest_settings_screens.py through its import closure and refused the first fix publish. The tip
  check already watches that red (ops_watch tip:red, its own item, closed RIMMANDRAKE_FIX_TIP_CHECK_RED_B55B68BB reopens on
  it). This run kept its fix off that file.
