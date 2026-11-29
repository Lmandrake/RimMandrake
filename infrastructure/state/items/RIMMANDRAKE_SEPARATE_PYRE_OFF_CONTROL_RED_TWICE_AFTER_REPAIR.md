# RIMMANDRAKE_SEPARATE_PYRE_OFF_CONTROL_RED_TWICE_AFTER_REPAIR

## spec

Two runs on 2026-11-25, after the visit 9 repair (ff4f67c6f6: OFF_CONTROL_HOLDS includes furnaceThermalEnabled), read
`burn_line_off_control` FAIL: ArchBig harness_rerun F6CADE57_b
(`design/concepts/Pyrelands/version/in_game/harness_rerun_20261125/F6CADE57_b_modcheck.log` line 85, 9 fires) and the
SteveDesktop filler at 16:46Z (10 fires, finding PYRELANDS_BURN_LINE_OFF_CONTROL_FAILS_8F7D43). In both runs the row ran
13 s after `burn_line_burned_share`, whose wind-off arm burned 0.68 of the open ground on the same map. Visit 9 read PASS
on a fresh site.

Tell two causes apart:
- (a) SITE or scene: fires that are left inside a burned map survive the extinguish. Then the control must run on a fresh
  site load, or before burned_share.
- (b) MOD: MapComponent_BurnLine relights an existing front while burnLineEnabled is off. Then fix the mod, test first.

Experiment: on the same build, run burn_line_off_control alone on a fresh site, and again right after burned_share. If
(a), give the row its own site (or run it first). Then show the planted PYRE_PLANT_BURNLINE_TOGGLE_IGNORED=1 FAIL and the
real PASS.

## refs

file: src/RimMandrake/Pyrelands/validation.py
file: src/RimMandrake/Pyrelands/Source/MapComponent_BurnLine.cs

## verify

- burn_line_off_control reads PASS on the real build and FAIL with PYRE_PLANT_BURNLINE_TOGGLE_IGNORED=1, in the burn_line
  chain after burned_share as well as alone.

## criteria

- The cause is classed SITE or MOD, with the live reading that tells them apart.
- The repair (the scene's own site, or the mod fix) is landed, and the row is seen PASS real and FAIL planted.

## Acceptance test

none offline: the classification needs the live game.
