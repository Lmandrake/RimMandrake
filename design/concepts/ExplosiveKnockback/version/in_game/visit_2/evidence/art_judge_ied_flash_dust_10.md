VERDICT: PASS

# Look 10 (fresh judge): sc_ied_flash_dust, run ied_dust_shadowfix_z140

Bar: blast_show_fire_and_flash. Question: does any picture show a flat grey sheet, puff or cell square drawn over the
burst's white and yellow light? Each picture `D:\RimTest\data\scratch\ied_dust_shadowfix_z140_<n>.png` (576 px, 9x9
cells) was viewed at full size. The flat-grey pixels were mapped to their 64 px cells
(`D:\ClaudeWork\rimmandrake\scratch\judge10\mask.py`, magenta masks `side_<n>.png`).

How the cell squares were identified: in blasts 1, 7 and 8 the large grey areas are hard-edged, cell-aligned squares.
Inside them, R and G are fixed at 214 and 215 while B varies (161 to 215). The grass pattern of the lit ground shows
through. Leaves and tentacles of the giant plants beside the pad are drawn over the squares and are not darkened. The
values match Creature Behaviors' canopy ground tint exactly: `RM_ShadeOverlay.cs` draws colour (0, 0.03, 0.02) at
TintAlpha 0.16 at filth altitude, and 255 x 0.84 = 214, with G at 215. So the squares are the shade that the giant
plants' canopies cast on the ground. They are not dust and not a puff.

Only the off-screen capture draws this tint over the glow flecks. The game's own frame draws the tint under the flash
(header of `scene_blast_show.py`, lines 98-101). The evidence pair `visit_2/evidence/canopy_artboard_capture.png` and
`canopy_screen_frame_crop.png` shows the same thing: in the capture the tinted cells are a grey square over the burst,
and in the game frame the fire is clean over them. That pair came from an earlier build, when the flecks had a lower
renderQueue. The flecks now draw at renderQueue 3171, so in the game frame they can only draw further above the tint.

- Blast 0 (0.00%): 7 px, all on the antialiased rim of the IED's debris sprite at the centre. No sheet, no puff.
- Blast 1 (0.39%):
  - 1256 px in one cell square (cell 7,0, top right). This is the canopy tint of the purple tentacle plant whose
    tentacles are drawn over it: ground shade, shown over the light only by the off-screen capture.
  - 24 px on the rim of the centre debris.
- Blast 2 (0.00%): 16 px on the rim of the centre debris. Nothing else.
- Blast 3 (0.00%): 12 px on the rim of the centre debris. Nothing else.
- Blast 4 (0.02%): 54 px on the lit faces and rim of the grey stone shard at the centre. That is thrown stone, a part
  the bar asks for. No sheet.
- Blast 5 (0.01%): 25 px on the rim of the centre debris. Nothing else.
- Blast 6 (0.01%): 17 px on the rim of the centre debris. Nothing else.
- Blast 7 (0.98%):
  - 3238 px in a 1x3 cell strip (cells 8,0 to 8,2, right edge, top). This is the canopy tint of the yellow giant plant
    whose leaf is drawn over it: ground shade, shown over the light only by the off-screen capture (zoom
    `judge10\z7_tr.png`).
  - 14 px on the rim of the centre debris.
- Blast 8 (0.35%):
  - 1156 px in a 1x3 cell strip (cells 0,0 to 0,2, left edge, top). It has the same signature as blast 7 (R/G 214/215
    fixed), under the yellow plant's leaf: ground shade, shown over the light only by the capture.
  - 21 px on the rim of the centre debris.
- Blast 9 (0.00%): 13 px on the rim of the centre debris. Nothing else.

No picture shows a dust puff, a grey sheet or the vanilla DustPuffThick over the flash. Every burst shows a whole-frame
white and yellow flash, rays, and dark debris at the centre. The bar holds.

## Other flaws seen

- Wrong test (owed by the drive item that holds `ied_flash_dust.py`, not fixed here because this brief forbids
  commits and that live run holds the file):
  - `src/RimMandrake/ExplosiveKnockback/proof/ied_flash_dust.py` does not hold the canopy ground tint off.
    `scene_blast_show.py` does hold it off (TINT, the "tint hold").
  - So the check counts the giant plants' canopy shade as "flat grey". The capture draws that shade over the glow.
  - This is why the reading here is UNDECIDED (0.98%) on a build with no dust fault.
  - An earlier capture showed 10.8% grey from this tint on one blast. With that much tint in a frame, a correct build
    could read FAIL.
  - Smallest fix: hold `canopyGroundTint` off for the run, as `scene_blast_show.py` does, or clear a canopy's reach (12
    cells) of giant plants around each pad, not 13x13. Then rerun.

## Polish

- polish: blasts 4, 5 and 6 show faint hard-edged lighter cell patches and orange wavy terrain-border lines through the
  glow. These are terrain edges in the off-screen capture (judge 9 noted the same capture defect). They are not grey and
  not burst art.
- polish: at 64 px a cell, every frame is almost wholly blown out to white and yellow (near-white 42 to 69%). The
  fireball's shape cannot be read at this moment. That is expected for a flash frame and is not judged here.
