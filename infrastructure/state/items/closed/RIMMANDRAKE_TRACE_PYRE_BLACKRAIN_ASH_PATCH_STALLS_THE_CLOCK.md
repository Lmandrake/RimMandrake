# RIMMANDRAKE_TRACE_PYRE_BLACKRAIN_ASH_PATCH_STALLS_THE_CLOCK

Filed by the work run of HARNESS_REPAIR_CAUSE_CD195767_2 (work bundle WB-pipeline-test-lane-20261212-035600), as the
remainder of that item: its harness fault is fixed at 0972d4429848, and what it hid is this stall.

## spec

- Row `blackrain_wash_vs_clear_patch` of the Pyrelands chain `cinderfall` (`src/RimMandrake/Pyrelands/validation.py`
  `_ten_cinderfall`): two equal LayAsh patches, each from a reload of `skies_noon`, one under Clear and one under
  `RM_FE_BlackRain`, then a 2500-tick wait (`WASH_TICKS`), then `wash_verdict`.
- On Steve1 the game nearly stops right after LayAsh under black rain, so the row never reads a verdict:
  - testq `J20261212T013227Z-85faf6` (runner 6135ea715f): the first chunk after LayAsh stepped 489 of 1500 ticks in
    60 s (8 ticks/s). The run's 93 chunks averaged about 170 ticks/s (1086.5 s).
  - testq `J20261212T041642Z-e6ca80` (harness fix 0972d4429848): the first chunk's start call (500 ticks, a 45 s wait)
    overran the bridge's 60 s call window, so the game's main thread stalled 15 s or more.
- Normal speed in the same runs: the Clear leg with the same LayAsh and waits; the black-rain leg's 4500-tick wait
  before LayAsh.
- Suspects to separate in the game (none is measured): Ignition `RM_AshKernel.Step` rain wash together with
  `HeatAshSky.ShowAsh` over the new ash cells; `PyrelandsAshField.MapComponentTick` overlay rebuild
  (`WholeMapChanged(Things)`) when black rain wets ash; a site cause (the burnt `skies_noon` map).
- Class first: MOD (a mod's per-tick or per-frame cost) or SITE (the staged map). Read `jawa/safe_advance
  action=status frameSamples=true` during the stall (stepMs against frames says whether ticks or frames cost) and the
  FIRST exception in Player.log.

## verify

`python3 src/RimMandrake/Utils/testq/testq.py submit Pyrelands --chains cinderfall --purpose commission --by <SEAT>
--sha <the fix's published sha> --profile targeted`, and the row `blackrain_wash_vs_clear_patch` reads PASS or FAIL
(`testq.py show <job>`). A FAIL is a verdict.

Acceptance test: none, the stall shows only in the live game on Steve1; the deciding reading is the row's verdict in
the testq run above.

## criteria

- the class (MOD or SITE) is recorded on this item with its reading (frame stats, Player.log) before any fix;
- the row `blackrain_wash_vs_clear_patch` reads PASS or FAIL in a testq run at the fix's sha.

## refs

file: src/RimMandrake/Pyrelands/validation.py
file: src/RimMandrake/Ignition/Source/Kernel/RM_AshKernel.cs
file: src/RimMandrake/Ignition/Source/Game/HeatAshSky.cs
file: src/RimMandrake/Pyrelands/Source/PyrelandsAshField.cs
file: src/RimMandrake/Pyrelands/Source/PyrelandsIgnitionBridge.cs
