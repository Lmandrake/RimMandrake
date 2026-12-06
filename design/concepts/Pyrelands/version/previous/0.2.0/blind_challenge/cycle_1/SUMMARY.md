# Pyrelands 0.2.0 — blind challenge, cycle 1

Unit: RIMMANDRAKE_JUDGE_PYRELANDS_BLIND_CYCLE_ONE_TESTS_FIRST (seat BENCH, detached).

## Start time
2026-11-27T17:44:56Z (UTC), before any mod file was opened.

Blindness note: the launcher's brief told me to read the brief whole, and the brief carries the
"Steward's decisions" section in its own text, so I read that section before lane 1. It holds dated
Conductor hold/release/re-pin lines on 0.1.0 (no findings, no test results). Nothing else on the
sealed list was opened before lane 1 was committed.

## Lane 1
Resumed 2026-11-29T07:46Z (UTC) after the first run (stopped by pipe stop ct_000271, then killed from outside) left only the
skeleton; still blind: nothing on the sealed list was opened before this section was committed.

`lane1/run_lane1.py` (C# `lane1/BlindLane1.cs` against every Verse-free kernel file, plus Python reads of the settings, defs and
source) wrote `lane1/lane1_rows.jsonl`: **75 rows: 29 PASS, 4 INFO, 42 UNSETTLED, 0 FAIL** [measured].
- The 8 offline bars: every one has PASS rows and no FAIL (ash probe parts and refusals, the four ash cells, the bonus clock,
  black-rain watering, the ash-slider sweep; settings scribe defaults, slider ranges, masters, readers, world switch; plain
  switches and gates on conditions; engineered text; firebreak and breaker cut, sprayer kept; art paths resolve; the
  crestfeather's own picture and only the hawk dropping it).
- Stage-6 kernel halves, all PASS: Fire pace sweep, wind probes never sideways or back, carry plan conservation, foam-path
  target, furnace warmth and charge, roof wither conservation (deaths spread over 24 long ticks, 0.63..1.40 days), hawk
  letter, trophy and drop rules.
- 42 UNSETTLED rows are `not_kernel`, one per bar that proves at Stage 6 or later (every locked bar but the 8 offline);
  each names its kernel-half rows where it has them.
- INFO: (a) the probe's gate-off refusal text still names "the Baroque Biomes roster toggle", which the gate no longer
  reads (text only); (b) at slider edges (watered fertility at the cap 2.0, or set below dry) the bar's comparisons lose
  their sense by the player's own setting, never at shipped values; (c) "a game that still works with every switch off"
  is a runtime fact, not decidable offline; (d) every labelled def has a description.
- Three faults of lane 1's own new tests were seen on its first run and fixed before this record (harness, not the mod):
  a future-dated burn stamp counted as "age"; a `Biome == null` check matched as a biome-name read; the fire-clock
  label's generic "the biome's" (the standing-burn trait, biome data) matched as naming a biome.

## Lane 2 reruns
`lane2/rerun_offline.py` reran every `offline` and `record` test of `version/test_table.json` with its recorded command
(`lane2/reruns.jsonl`): **37 of 37 match their recorded verdict** [measured]: 34 PASS, and 3 UNRUN as recorded
(T_SCENARIO_BURROWER_FLEES, T_SCENARIO_FIRE_DUTY, T_SCENARIO_FIRE_NO_FLEE: their files do not exist, "specified, not built
(Stage 3)"; they decide no offline bar). Every decider of the 8 offline bars PASSes: T_ASH_PROBE_OFFLINE, T_DEFS_OFFLINE,
T_CUT_STAYS_CUT, T_SETTINGS_SWEEP_OFFLINE, T_SETTINGS_SCREENS, T_SITE, RECORD_ART_SHEET, T_CONDITIONS_NOT_BIOME_OFFLINE,
T_CRESTFEATHER_OWN_ART_OFFLINE. T_BURN_LANES (the slow one) PASSed in its own run.
After the two check repairs, `rerun_relation.py --old d971eb334b` named 4 offline checks touched; all 4 PASS
(`lane2/reruns_after_fix.jsonl`). Lane 1 rerun at the fix: no FAIL (`lane2/lane1_rows_after_fix.jsonl`, 29 PASS).

## Planted
`lane2/planted_faults.json`, 30 faults (`lane2/plant_faults.py`, private WINBUILD_ROOT, baseline first, tree clean after):
kernel 5 (RM_FireEcoKernel), game-side callers 8 (PyrelandsAshField x4, Patch_FurnaceBeastHeatImmunity x2, RM_TerrainDig,
PyrelandsFireSense), gate 2, settings 7, defs and art 8. **27 of 30 caught** [measured] (a new FAIL row of a decider of the
fault's bars, or of lane 1): 20 by a decider, 7 by lane 1 alone. The three that no offline check caught:
- PF_LABEL_NAMES_BIOME was caught by lane 1 only; PF_CALLER_BONUS_SWITCH_IGNORED by nothing. Both are Problems against
  the checks (Faults), now repaired: each repaired decider is red on its plant and green on the real build.
- PF_CALLER_RAIN_WATERS_UNDER_ROOF (black rain waters a roofed cell): caught by nothing offline; no bar's words claim
  that a roof keeps the black rain's water off, and the probe reports the cell faithfully (watered=True, rainOnCell=False):
  not a Problem; its in-game half is the Stage-6 scenes'.
- PF_DIG_IGNORES_SWITCH: an equivalent fault: the shovel designator's `Visible`, its work giver and its job's FailOn still
  read the switch, so nothing a player sees changes.
Faults caught by lane 1 but not by the bar's own decider, then checked against the wider offline suite: PF_ASH_BONUS_FADES
_TWICE_AS_FAST (T_FUZZ red), PF_TEXT_ABOUT_PROMISES_MIGRATION (T_CUT_STAYS_CUT red); PF_FIREBREAK_KERNEL_CASE_BACK (an unused
constant) and PF_SPRAYER_DEF_GONE (the sprayer has its own Stage-6 bar, inv_firefoam_sprayer) need no offline decider.

## Faults
`lane2/faults.json`: **2 Problems, both against checks, both FIXED at 14f90d8f00; 1 Polish** [measured].
- RIMMANDRAKE_CATCH_PYRE_SWITCH_LABEL_NAMING_BIOME_DECIDERS_GREEN (bar mechanics_switch_plain_no_biome): a switch label
  naming the biome passed every decider. The mod is right today.
- RIMMANDRAKE_CATCH_PYRE_BONUSAT_SKIPS_SWITCH_SWEEP_GREEN (bar inv_settings_gate): BonusAt without freshBurnBonusEnabled
  kept stamped scars fertile up to 6 days after the switch went off, every decider green. The mod is right today.
- Polish: the probe's gate-off refusal still names "the Baroque Biomes roster toggle" (one line on version/polish.md).
No Problem against the mod was found: lane 1 found no FAIL, and the callers read (ash field probe and postfix, roof wither
comp, hawk sighting letter) keep the kernels' promises.

## Fixes
`lane2/fixes.jsonl`: two check repairs, each with `plant`, `red` (the repaired check on its plant, rc 1, at 14f90d8f00) and
`green` (the repaired check on the real build, rc 0, at 14f90d8f00), plus `before` (the unrepaired check PASSed on the same
plant, `planted_results.jsonl`). `maturation.py red-seen` recorded both deciders (patches in `lane2/patches/`). Check
repairs owe no fresh reader; no mod code was changed.

## Pipeline defect found and fixed
`maturation.py certificate Pyrelands --to in_game --run` (run to clear the next step's stale-stamp refusal) overwrote the
stamps of the three specified-not-built scenario tests with `ran: true, rc 2, FAIL` ("can't open file"): a test that could
not be looked at read as a failed one. Fixed in `judge_certificate.run_offline` (a missing command file is stamped
`ran: false, UNRUN`, listed as not run, never failed), item RIMMANDRAKE_FIX_CERTIFICATE_RUN_STAMPS_UNBUILT_TESTS_AS_FAIL,
**1db2ef6670**; acceptance test `src/RimMandrake/rimflow/acceptance/guard_certificate_missing_file_accept.py` FAIL 3/8 on
the parent, PASS 8/8 on the fix; 199 pipeline checks green at publish. `maturation_advance` was recalibrated (its brief,
maturation.py, changed): CALIBRATED, 3 of 3 planted cases. Both fixed files were already FLAGGED, so no fresh reader is
owed. The certificate was then rerun: **CERTIFICATE Pyrelands (to in_game): OK**, the three tests stamped UNRUN.
Seen, not mine: a full `refusal_contract.py calibrate` also re-ran `set_down_judge`'s free check, and 4 cases (n01, n10,
n11, n16) came out the other way, over its limit of 3; that registry change was not committed (it is not this run's).

## Steward's decisions enacted
None. The sealed file (`Pyrelands-1795938317.md.sealed.md`) holds six dated 0.1.0 lines (holds, releases, a re-pin, a bar
added); every hold in it is released, and none asks anything of this cycle.

## Tests edited
`tests_edited.json`: `selftest_pyrelands_conditions_not_biome.py` (T_CONDITIONS_NOT_BIOME_OFFLINE: + the label check, + two
mutants) and `selftest_pyrelands_settings_sweep.py` (T_SETTINGS_SWEEP_OFFLINE: + fact bonus_switch, + one mutant). Nothing
removed or loosened.

## Unsettled
42 lane-1 `not_kernel` rows, one per bar that proves at Stage 6 or later (none names an offline bar): the in-game scenes
settle them. 'A game that still works with every switch off' (inv_settings_gate) is runtime: its in-game half is the
scenes' switch-off controls (INFO row, not a deciding offline claim). `code_review_status.py check` reads UNREADABLE on both
edited tests: the mod's certificate is stale on most bars (`maturation.py certificate Pyrelands --run`), not this edit.

## Exit
offline_bars: {ash_fertility_probe: green, biome_text_says_engineered: green, inv_firebreak_firefoam: green, inv_lightning_breaker: green, inv_settings_gate: green, inv_art_and_text: green, mechanics_switch_plain_no_biome: green, crestfeather_has_its_own_look: green}
problems_open: 0
exit_met: true

## Owed
Nothing from this cycle: both Problems were check repairs, shown red on their plant and green on the real build (no fresh
reader owed). The Polish line waits on version/polish.md for the next run that changes RM_FireEcoKernel.cs.
