# The pit edge rule for the FlowWorks builder

Art trial of 2026-12-27, run on FlowWorks 0.4.2 in the game Steve4 (RimWorld 1.7). No shipped code changed. The trial code is in
`code\` (`RM_EdgeTrial.cs`: ground kinds, brightness, textures; `RM_EdgeTrialDraw.cs`: the drawing, mode `g`; `hooks.diff`: where it
joins the 0.4.2 source). It is trial code: read it for the maths and write the shipped version clean. The defaults inside `RM_EdgeTrial.P`
are the first round's; the values below won.

## The rule

- Replace today's fixed cream lip (`LipBand` 0.07, `StepLipAlpha`, colour 255,248,232) on every rim, and draw the new lip on the
  undug square round the pit too. Today `JoinLips` returns 0 when `d <= 0`, so the outer rim has no lip and the inner rims have one.
- Kind of ground, from the ground's own data:
  - carpet: no lip;
  - a laid floor (`layerable`): `wood` when its cost has a Woody stuff, else `crisp`;
  - Mud or Marsh: `mud`;
  - other natural ground with the `Diggable` affordance that is not stone or ice: `loose`;
  - all other natural ground: `glass` when its brightness is under 0.17, else `crisp`.
- `luma` = 0.30 R + 0.59 G + 0.11 B of the mean of the ground's texture, times the paint colour. Cache it by (terrain, paint).
- `K` = `RM_PitReliefMath.StepK(depth)`, and 1 on the undug square.
- Brightness step of the lip = max(luma x (ratio - 1), min / K). Where ratio is 1 there is no light lip.
- Sun: step x 1.2 on a side that faces the sun, x 0.7 on a side that faces away.
- Bright floor (luma over 0.48): the lit side gets a step of at least 0.30; the side away from the sun gets black at alpha up to 0.30.
- Lip colour = the ground's own hue at full brightness, mixed with cream (1, 0.97, 0.91) by `white`. Solve the alpha that brings the
  ground to luma + step (at most 0.98).
- The dark line = the ground's own mean colour x 0.22, not pure black. The bites use the same colour.
- Lip width = max(width, line width now x 1.6), or x 2.6 for loose and mud, so the lip stays outside the line when the line widens.

| kind | width | ratio | min | white | bites |
|---|---|---|---|---|---|
| crisp | 0.08 | 1.5 | 0.20 | 0.30 | none |
| wood | 0.07 | 1.4 | 0.12 | 0.10 | none |
| glass | 0.06 | 2.2 | 0.22 | 0.45 | none |
| loose | 0.24 | 1.25 | 0.11 | 0.35 | 0.90 |
| mud | 0.22 | 1.0 | 0 | 0.10 | 0.85 |

Textures (`textures\`, alpha only, 1024 x 64 for 8 squares, the pit's side at the bottom row): `lip_crisp.png`, `lip_loose.png`,
`bites_loose.png` (dark, drawn over the lip at the outline's queue).

## Zoomed out

Weaken the lip of crisp, wood and glass as it widens; leave loose and mud as they are. Values shot and judged:

| camera rootSize | crisp ratio, min | wood ratio, min | glass ratio, min | bright shade |
|---|---|---|---|---|
| 9 | 1.5, 0.20 | 1.4, 0.12 | 2.2, 0.22 | 0.30 |
| 24 | 1.37, 0.15 | 1.30, 0.09 | 1.85, 0.16 | 0.24 |
| 40 | 1.30, 0.12 | 1.24, 0.075 | 1.72, 0.13 | 0.20 |

Glass has values at 24 and 40, but no glass picture was shot there.

## What must change with it

- `RM_PitLipOcclusion.cs` (about lines 414-422) draws the lip strip again over a standing pawn's cover, with `LipBand` and
  `StepLipAlpha`. It must use the new lip, on the outer rim too. The trial did not change it: no pawn stood in a trial picture.
- A `Texture2D` made at run time did not repeat along u in the trial, although it was made with `wrapMode = Repeat`. The trial folds u into 0..1 itself.

## Judge readings (score of 30, mean over the grounds, blind and shuffled; the judge was picture_judge.py, answered by Claude Opus 5.6)

| round | today | black only | recommended | same, pure black line |
|---|---|---|---|---|
| daylight, 13 grounds | 12.4 | 15.5 | 20.2 | 18.8 |
| dimmed by half, 13 grounds | 13.2 | 14.9 | 20.3 | 19.1 |

First round, 13 grounds: today 11.6, black only 16.5, pale on every rim 13.2, by material 18.5, light by direction 18.5, material and
direction 18.8, this rule's first form 19.5, a stronger form 18.2.

Zoomed out, 6 grounds, rootSize 24: today 11.3, full lip 16.8, weakened lip 17.2. rootSize 40: today 9.2, full 14.3, weakened 14.2.
The full lip won on dirt and mud at both zooms. The weakened lip won on black tile and wood at both; rough stone and white tile split.

"Dimmed by half" is the daylight picture times 0.5, not a dark hour in the game. All pictures used one fixed sun from the north-west.

## Not solved

- On a bright floor, zoomed out, the lit lip ends in a small spike at each outer corner: one half of the corner square is lit and the
  other half is shaded. Fading the lit half to nothing in that corner square should remove it. That fix is not tested. The reader of the page also found the lit lip on white tile too bright when zoomed out: try a lit step under 0.30 there.
- The judge still asks for a dark line that varies a little in width on stone and tile, and finds the line heavy when zoomed out.

## Faults seen in the shipped 0.4.2 on the way

- `Collar` (`RM_ExcavationWalls.cs`, about line 1150) prints the squares round a cut with `FaceMat(t)`, which drops the floor's paint, so
  painted tiles lose their colour in a ring round the pit. The trial used
  `FaceMat(map.terrainGrid.GetMaterial(t, c.IsPolluted(map), map.terrainGrid.ColorAt(c)) ?? t.DrawMatSingle)` and the ring kept its colour.
- A coated wall leaves small bare brown chips at the inside corners on the north side. The coat covered 109 of 151 dug squares of one
  trial pit and gave the reason "No wall rises from this square" for others. The judge named the chips on several floors.
- `RM_FaceMaterial.MakeJoints` shows no upright block joints in 1.7. The probable cause is the same texture that does not repeat. Not tested.
- The fixed alpha of today's lip assumes a mid-bright ground. By calculation it brightens slate about 2.9 times against the intended 1.45.

The page, the pictures, the trial code and the textures are in `D:\ClaudeWork\rimmandrake\art\pit-edges-2026-12-27\` on SteveDesktop and Archmagi.
