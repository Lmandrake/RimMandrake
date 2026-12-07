# GimmeSomeSlack 0.4.0 — blind challenge, cycle 1 (judge-1796606538)

## Start time
2026-12-07T01:25:11Z (UTC), written before any input was opened.

## Lane 1
Blind, from the 17 in-scope bar texts (record.json inventory `what` fields), the shipped settings (`AerialSettings.cs`), the
defs and patches, and the kernel `Source/Aerial/AerialMath.cs`, compiled with the shipped `FallenUnkink.cs` polish and the
Verse-free Core so the fallen wire is the drawn one (`FallenPolishHooked=True`). Command:
`python3 design/concepts/GimmeSomeSlack/version/blind_challenge/cycle_1/lane1/run_lane1.py` (`--kernel <file>` swaps a staged file).

Rows [measured]: 45 = 24 PASS, 1 FAIL, 4 INFO, 16 UNSETTLED (all `not_kernel`; every bar in scope proves at stage 6 or later
per the brief: 0 offline bars in scope).

- FAIL `L1_WIREJOB_UNLINK_CREATES_NO_POWER` (unlink_is_colonist_job): `AerialMath.OrderUnlink(Cut, wireWorkIsJob=true)` returns
  `Unlinking`, a state that `SpanCarriesPower` and `SpanIsPhysicallyUp` read true: a cut wire ordered down would bridge its two
  nets again and hang strung until a colonist takes it down. Whether a caller reaches it is lane 2's question.
- INFO: a pole with id 0 never exempts its retracting colonist; along-span wind leaves a wire still; at sway strength >= 1.5 the
  lean plus shiver can swing a wire's middle above its chord; the shipped polish is hooked.
- Harness repairs made before the commit (my instrument, not the mod): the settings-placement row first matched the Scribe
  line; the wind end-swap compare was 2 % per component over a 30 s window that is not a whole number of periods (now
  direction cos >= 0.98 and magnitude within 0.85-1.18); the shock-cell compare used a 0.002-cell raster that missed
  0.003-cell corner cuts (now an exact split, slivers under 0.01 cell free either way); the blocked-ground row counted 0.04-cell
  nicks of a wall edge (now fails past 0.15 cell in; worst seen 0.073); the "rise above the chord" bound was mine, not the bar's
  (now INFO).

## Lane 2 reruns
`lane2/rerun_offline.py` reran the 13 offline deciders of the 17 bars with their recorded commands: 13 of 13 match their
`runs_today` verdict [measured] (`lane2/reruns.jsonl`; whole-suite count moves are noted beside the row, verdicts equal).

## Planted
18 faults in `lane2/planted_faults.json` (10 kernel or patch, 8 game-side callers), run by `lane2/plant_faults.py`; baseline
lane 1 FAIL only `L1_WIREJOB_UNLINK_CREATES_NO_POWER`, aerial selftest 365/365; tree clean after [measured].
- Caught offline (10): PF_K_PLANNED_CARRIES_POWER, PF_K_UNLINK_INSTANT_WITH_JOBS, PF_K_LAUNCH_WARN_IGNORED, PF_K_RETRACT_SKIPS_CUT,
  PF_K_LEAN_ONE_SIDE, PF_K_CALM_SWAYS, PF_K_FALLEN_CELLS_POINTS_ONLY, PF_K_ZAP_PERSON_ANIMAL_STAGGERED, PF_K_SALT_LIKE_FRESH,
  PF_P_SEA_LIKE_FRESH.
- Equivalent mutants (2): PF_K_LAUNCH_NAMES_CUT (callers only pass physically-up spans), PF_G_DIALOG_IGNORES_WARN_SWITCH (the
  dialog's caller checks the switch first).
- Game-side, not offline (6): every in-scope bar proves at stage 6, so these are the live scenes' to catch. Caught live in this
  round (Steve2): PF_G_RETRACT_LEAVES_FAR_HALF and PF_G_PLAYER_LINK_INSTANT (with PF_K_UNLINK_INSTANT_WITH_JOBS), by
  sc_wire_jobs_live after its repair. Not run live here: PF_G_DEAD_FLOOR_ZAPS, PF_G_DEAD_END_ELECTRIFIES_WATER,
  PF_G_DRY_GROUND_CONDUCTS (their scenes sc_shock_floor_live and sc_electrified_liquid_live stage dead and dry controls by
  their text [guess ~75%]; stage 6 runs them). PF_G_CUT_SPAN_UNLINK_ORDERED survives every decider: Polish below.

## Faults
`lane2/faults.json`, 3 faults:
- Polish RIMMANDRAKE_STOP_CUT_WIRE_UNLINK_REPOWERING_ITS_NETS (against mod; the lane-1 FAIL row is named in its evidence):
  the kernel's OrderUnlink(Cut) with jobs on returns Unlinking (carries power); the only caller orders it on Up spans only.
  Line on `design/concepts/GimmeSomeSlack/version/polish.md` with `risk:`.
- Problem RIMMANDRAKE_STAGE_GSS_RETRACT_SCENE_FAR_POLE_NEVER_STOOD (against check sc_wire_jobs_live): FIXED 7f4fe98be3.
- Problem RIMMANDRAKE_STAGE_GSS_WIRE_JOB_SCENE_WORKER_TOO_FAR (against scene sc_wire_jobs_live; found by the scene's first live
  run): FIXED 7f4fe98be3.

## Fixes
`lane2/fixes.jsonl`, 2 check repairs, both at 7f4fe98be3, on Steve2 (gimmesomeslack tier), release DLL 3af00d6fc8b5d9be [measured]:
- green: sc_wire_jobs_live 9/9 PASS on the release build.
- red: retract plant (DLL 5b2c550b) -> only WJ1_retract_clears_far_pole_half FAIL; link and unlink plants (DLL 25529b97) -> the six
  link and unlink rows FAIL, the retract rows PASS. rc is the scene's own rule (1 on any FAIL), read from its summary line.
- The test lane could not route the 0.4.0 aerial scenes at all ("no program reads a verdict"): repaired in the lane,
  c8988faa8a (`src/RimMandrake/Utils/testq/stage6_checks.py` route and reader for the six `validation_aerial.py` flags, test
  first in `selftest_stage6_checks.py`). The lane's dispatch clone had not yet pulled it, so the runs here were driven by hand
  on Steve2 with the lane's own runner (`stage6_checks.py run`).
- No mod code changed: no `unit` row, no reader owed (check repairs).

## Steward's decisions enacted
None: the steward decisions on record are of earlier versions; none names a bar in this round's scope.

## Tests edited
`tests_edited.json`: `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` (sc_wire_jobs_live) three times: the far pole (950fbea055),
the worker staging (b7a2b3c6d3), the far-half read narrowed to the cut p1-p3 wire (7f4fe98be3). No read loosened, no row removed.

## Unsettled
- judge-verify printed 44 findings claimed fixed; none names a bar of this round's 17 (all are 0.1.0 to 0.3.0 bars or none).
  Not ruled here: this round challenges only the new and changed bars' checks (standing_rulings §One blind round per mod version).
- Live scenes of the other 0.4.0 bars (shock floor, electrified liquid, zap bodies, ignition wind, fallen curve) were not run here;
  stage 6 runs them, and the lane now routes them.

## Exit
offline_bars: {}
problems_open: 0
exit_met: true

## Owed
- The lane's dispatch clone pulls c8988faa8a at its next tick; until then a testq submit of a 0.4.0 aerial scene is refused.
- A fresh read of the lane fix (stage6_checks.py), by the new-machinery review filed at the end of this run.
