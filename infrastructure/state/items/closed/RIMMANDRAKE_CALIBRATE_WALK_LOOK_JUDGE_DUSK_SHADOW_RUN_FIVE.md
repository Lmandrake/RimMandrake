## Context
Ignition 0.2.0 `walk_look_arrival_1.json` (build `c9518f078cd45c890a91bc5f84070d7a221f6ba4`, sha `1e1022790a8809e3dbcec4746f164cb164c903f5`, captures `/mnt/d/RimTest/data/showings/walk_look_Ignition_20261214_075127_rm_walk_look_ignition_1797263428`, savegame `IGNITION_0.2.0_WALK_REBUILT_20261214_075649.rws`) named 10 defects plus 1 staging timeout. Nine mod/art/walk-staging defects (plus the `play_zoom.py` transient timeout retry) were fixed in `RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_FIVE`. The remaining defect line (Station 6 Blast, named by 2 of 3: passes 2 and 3) is a verified judge error on unmodified vanilla RimWorld `SectionLayer_SunShadows`; nothing was changed in Ignition's mod code for it.

Acceptance test: none, calibrating the `walk_look` judge brief/rubric is outside this steward run's authority (steward rules forbid changing the judge's brief, rubric, or calibration).

## Judge error documented (unchanged in Ignition mod code)

### Station 6 Blast: unmodified vanilla `SectionLayer_SunShadows` east-southeast shadow cast by the granite shed (`look/06_Blast/t31_x17_z66.png`, `look/06_Blast/t40_x17_z69.png`, `Blast.png`)
- Judge claim (`[2/3]` overrun): "smoke/soot patch east of shed cut off in straight line: The speckled, warm-lit haze east of the shed stops in a hard straight vertical line about 535 px from the left, partway across a cell. Left of the line are dark specks; right of it is plain darker soil, so the lingering smoke patch looks cut off with a ruler." (`look/06_Blast/t31_x17_z66.png`, cells `17,66,4,3`)
- What the tiles and savegame `IGNITION_0.2.0_WALK_REBUILT_20261214_075649.rws` (`ticksGame = 603`, `ticksAbs = 968009`) prove:
  - In `t31_x17_z66.png` (`574 x 480`, `95.67 px/cell`, granite block at `(16, 68)` centered at `x_px = 47.5`), the razor-straight vertical step occurs at `x_px = 267 -> 268` (`2x` coordinate `~535 px`), which maps to exact world `x = 18.79`. The left side is darkened by `-3.5` RGB (`41.7, 35.4, 32.6` vs `44.7, 38.9, 35.7`), and the line terminates abruptly at `y_px = 380` (`world z = 66.0`) at the bottom and at `world z = 71.0` in `t40_x17_z69.png` (`x_px = 267` again).
  - Station 6 Blast's granite shed occupies world `x = 6..10, z = 68..72` (outer bounding rectangle `x in [6.0, 11.0], z in [68.0, 73.0]`). Under the save's low sun angle, unmodified vanilla `SectionLayer_SunShadows` projects wall shadows east-southeast by `(+7.79, -2.0)` cells:
    - Shed east wall (`x = 11.0, z = 68.0..73.0`) projects to exact **`x = 18.79, z = 66.0..71.0`**, matching `t31_x17_z66.png` (`x_px = 267`, ending at `z = 66.0`), `t40_x17_z69.png` (`x_px = 267`, ending at `z = 71.0`), and `Blast.png` (`x_px = 281`, `15.0 px/cell`, `11.0 + (281 - 164)/15.0 = 18.80`).
    - Twin verification on Station 6 Blast's south granite room (world `x = 11..15, z = 62..66`, east wall `x = 16.0, z = 62.0..67.0`): `16.0 + 7.79 = 23.79`, matching the identical vertical shadow edge measured in `Blast.png` at `x_px = 356` (`11.0 + (356 - 164)/15.0 = 23.80`, `-4.2` RGB step).
  - Savegame XML confirms Ignition places nothing at `x = 18.79`:
    - `terrainGrid` `topGridDeflate` is uniform vanilla `Soil` (`61150`) across all of `x = 15..21, z = 65..73`.
    - `airPuffs` in Blast contains only two puffs at `(13.27, 70.0)` and `(13.35, 70.0)`; painted `SectionLayer_RMSmoke` ends at cell `x = 15` (`CloudQuad` max `x2 = 16.52`), over two full cells west of `x = 18.79`.
    - `Filth_Ash` at `z = 66` ends at `x = 16` (`(16, 66)`) and at `z = 67` ends at `x = 17` (`(17, 67)`), yet the vertical brightness step at `x = 18.79` is sharpest (`+7.8` RGB) at `z = 66.5..66.9` (`y = 300..340`) where no `Filth_Ash` and no smoke exist.

## Requested calibration
In `src/RimMandrake/rimflow/walk_look.py`'s judge brief, clarify that unmodified vanilla `SectionLayer_SunShadows` wall shadows cast *eastward* (dusk/afternoon sun, as well as westward dawn sun) across ground, ash, or smoke are base-game shadows and never a smoke/soot overrun defect.
