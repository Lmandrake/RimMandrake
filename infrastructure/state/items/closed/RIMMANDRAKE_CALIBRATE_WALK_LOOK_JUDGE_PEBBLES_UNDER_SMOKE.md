## Problem
In Ignition's walk look arrival 1 run 7 (`design/concepts/Ignition/version/walk_brief/walk_look_arrival_1.json`, capture folder `/mnt/d/RimTest/data/showings/walk_look_Ignition_20261214_111250_rm_walk_look_ignition_1797275519`), pass 1 flagged a defect at Station 6 Blast:

- Tile: `look/06_Blast/t48_x13_z72.png`, cells `13,72,4,3` (just west of Onesan's head at `(14, 71)`)
- Pass 1 claim: "Left of Onesan's head, three pebbles are drawn blurry and half-transparent, washed out compared with the crisp orange pebbles elsewhere on the map, so they look like ghost marks rather than stones."

Forensic inspection of the save (`/mnt/d/ClaudeWork/rimmandrake/instances/b/Saves/IGNITION_0.2.0_WALK_REBUILT_20261214_111934.rws`) confirms zero Ignition items, marks, or filth exist at `(13, 72)` — only vanilla `Soil` with `SectionLayer_TerrainScatter` pebbles seen through Ignition's translucent lingering blast smoke (`SectionLayer_RMSmoke` from the two blast `airPuffs` at `(13.3, 70)`). Because semi-transparent smoke (`AltitudeLayer.Gas`) draws over ground scatter, the vanilla soil pebbles beneath it naturally look softer and slightly washed out. (The separate pale spots on the charred concrete row in `t47`/`t48` were real `Filth_Ash` bleed from two cells away and were fixed in `Blast.cs` at `dd1036b62762`.)

`src/RimMandrake/rimflow/walk_look.py` line 280 already calibrates the judge against vanilla terrain scatter pebbles "on bare soil, a pit floor, partly under a pipe, or partly under grass", but does not yet mention pebbles seen through smoke or haze.

## Proposed fix
Extend the vanilla terrain scatter pebble calibration sentence in `src/RimMandrake/rimflow/walk_look.py` (and `design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md` + `src/RimMandrake/rimflow/selftest_walk_look.py`) to note that terrain scatter pebbles seen through smoke or haze (`under smoke or haze`) naturally look softer and washed out, never ghost marks.

## Acceptance test
`python3 src/RimMandrake/rimflow/selftest_walk_look.py` passes with a regression case verifying `walk_look.py` includes `under smoke or haze` in its terrain scatter pebble calibration.
