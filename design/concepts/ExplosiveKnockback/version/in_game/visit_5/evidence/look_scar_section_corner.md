VERDICT: PASS

# Look: sc_scar_section_corner (Explosive Knockback 0.3.0, in-game visit 5)

Check: `src/RimMandrake/ExplosiveKnockback/proof/scar_section_corner.py`. Each scar is placed on the top-right cell of a map section. The shots cover 14x14 cells, and the section corner is at the centre. The scar's own section is the south-west quadrant.
Bar `blast_show_crater_scar`: "A blast on open ground leaves an ugly scar: torn, burnt ground with a dark ragged rim, bigger for a bigger blast. The scar is still there days later. Rain and time wear it away, and a colonist can clean it."
The question: is the scar drawn whole across the section's east and north lines, or is it cut at a line?
Judge: a fresh blind judge. It did not make the work, and it did not touch the game or the bridge.

Pictures: `D:\RimTest\data\scratch\scar_corner_v5\RM_KnockbackBlast{Crater,Scorch}_20Wide_{before,after}.png`.
Judge crops are in `D:\ClaudeWork\scratch\judge_v5\`:
- `*_trip2.png`: before, after and the change map, with the section lines drawn in red.
- `scorch_corner_zoom.png`: the scorch corner at 4x.

## RM_KnockbackBlastCrater_20Wide at 84,67: PASS (the program also read PASS)
- The crater is drawn whole across both section lines. It is a dark ragged starburst rim with a torn brown centre, and it runs on without a break past the east line and the north line.
- No edge lines up with either line. The change map is bright in all four quadrants.
- NW changes less (0.54 of own) because of the crater's own shape. Its centre sits a little to the east of the corner, so the NW quadrant holds mostly the outer ragged rays and less of the dense centre.

## RM_KnockbackBlastScorch_20Wide at 118,67: PASS (the program read UNDECIDED, NE at 0.46 of own)
- The scorch is drawn whole across both lines. At 4x zoom the dark scorch runs on without a seam over the corner and up along the north and east lines.
- The scar's outline is ragged and irregular. It does not follow a line at any point.
- Scorch blots appear on top of the dark ground in the NE as well. So the scar draws there, and it is not hidden or clipped.
- NE changes less for two reasons. Neither one is a cut:
  1. The ground under it. In the before shot, about half of the NE quadrant is already a dark grey terrain patch. The measure is the share of pixels with luminance under 70: 0.50 in NE, against 0.04 in the own SW. A near-black scorch over dark grey ground makes little colour change.
  2. The scar's own shape. The scorch is a star with gaps of bare ground between its arms. One such gap of brown ground lies in the NE, between the north-east arm and the east arm. In the after shot, the share of near-black pixels (luminance under 45) is 0.58 in NE, against 0.85 in SW.
- The change map shows the same thing. NE is dark only where the scar's arms leave gaps, or where the ground was already dark. It is bright wherever the scorch covers brown ground, right up to the lines and past them.

## Polish (blocks nothing)
- polish: the program could compare the change only over pixels that were light ground before, or place the corner on uniform ground. Either way, dark terrain patches would not push a scar that is drawn whole into UNDECIDED.
