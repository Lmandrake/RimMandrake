VERDICT: PASS

Check: sc_scar_section_corner (ExplosiveKnockback 0.3.0, in-game visit 4, quicktest map, Steve2). Blind look by a fresh judge that did not make the work.
Promise under test: a blast scar drawn in its map section's mesh is drawn whole past the section's east and north lines, with no hard straight cut at either line.

Pictures looked at (14x14 cells, 16 px per cell, corner at the picture centre, north up):
- D:\RimTest\data\scratch\scar_corner\RM_KnockbackBlastCrater_20Wide_before.png and _after.png
- D:\RimTest\data\scratch\scar_corner\RM_KnockbackBlastScorch_20Wide_before.png and _after.png
- Zoom triptychs (before | after | change map, with the section lines drawn in magenta): D:\ClaudeWork\rimmandrake\judge_scar_corner\Crater_triptych.png and Scorch_triptych.png

## Crater (program: UNDECIDED, SE at 0.48 of own): PASS by look
- The dark crater body, its rays and its pale dust rim run on across the east line and across the north line with no break, step or straight edge at either line. The outline is round and irregular on all four sides of the corner. There is no cut.
- Why the ratio is low: the terrain under the scar is not the same in every quadrant. In the before picture, about 75% of the SW quadrant (and about 33% of NW) is a pale grey-green terrain patch. SE and NE are all brown soil. The dark crater changes the pale patch much more than it changes the brown soil, so SW's mean change is high. The step in the change map follows the edge of that patch in the before picture exactly, not the section lines.
- Check with brown-soil pixels only (pale pixels are those with R-B < 25 in the before picture; the same quadrant script gives the program's 46.2 / 22.3 / 34.8 / 24.1 on all pixels): SW 29.2, SE 22.3 (0.76 of own), NW 24.5 (0.84), NE 24.1 (0.83). All are above the 0.5 PASS bar.

## Scorch (program: PASS): PASS by look
- The black scorch and its splatter rays go on whole across both lines. The change map shows one continuous blot with no straight edge at the east or north line. The faint square patches in the change map are darker terrain cells in the before picture (also visible there), not cuts.

## Polish (blocks nothing)
- polish: the check's ratio depends on the terrain under each quadrant. A check that compares only cells of the same terrain, or that runs on uniform terrain, would not have needed this look.
