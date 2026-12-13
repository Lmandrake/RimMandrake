KEEP: no

# Art judge record: sc_blast_show, look 4 (fresh judge, Opus 5.5)

Run judged: `D:\RimTest\data\scratch\scene_runs\20261213T014950_scene_blast_show_Steve2_36972\` (16 PNG crops, 64 px a cell, plus checks.json and contract.json).
Grey-layer question: `D:\RimTest\data\scratch\ied_dust_green2_0.png` to `_9.png`, and `D:\ClaudeWork\rimmandrake\scratch\g2_8_after.png`.
Rules: `design/RimMandrake/art_judge_brief.md` and "a judge refuses flaws, not polish". I viewed every picture at full size. The 1600 px anti_soil pair I viewed at 1000 px. I made crops at 2x to check details. My scratch is in `D:\ClaudeWork\rimmandrake\scratch\judge4\`.

## blast_show_fire_and_flash: REFUSED

Bar: "A harmful blast shows a bright fiery burst: a white flash, a fireball that swells and dies, sparks and thrown dirt or stone from the ground it hit. A flame blast shows fire without the thrown dirt. Nothing of it is the vanilla puff or another mod's art."

- **Refused on `ied_soil_fire.png`** (tick 1). The words it fails are "A harmful blast shows a bright fiery burst".
  - About 50 of the crop's 81 cells are covered by flat, light-grey, cell-aligned squares with hard edges. They form a staircase and checkerboard over the whole burst. Only a white cross through the centre column and a yellow rim at the edges show the burst.
  - A pixel read of the cell centres explains the look. In the covered cells, red and green stop at 0xD6 and 0xD7 (214 and 215) where the light is saturated, so the white turns to flat #D6D7D7. The layer is therefore drawn over the light, not under it.
  - The layer has left by `ied_soil_scar.png` (tick 301), where the ground is plain soil, so it is a short-lived per-cell layer.
  - A player sees grey tiles where the fireball should be. This is a visible fault, not polish.
  - The picture cannot show whose layer it is (EK, Ignition's smoke, or the scene's set-up at tick 1 of the run).
  - What would pass: the IED fire frame shows the burst's white and yellow light across every cell the burst covers, with no flat grey cell squares over it.
  - Smallest fix: find the per-cell layer that draws over the flash on the IED pad at the blast moment. Either draw it under the flash or stop it from appearing. Then capture `ied_soil_fire` again. This is attainable and costs one code look and one rerun.
  - The criterion is sound. "Bright fiery burst" is plainly checkable in a still.
  - I did not fix this. My brief says "Do not edit any other file and do not commit", and my verdict must stay independent of the work. The launcher owns the filing.
- The other frames pass:
  - `he_soil_fire`, `he_rough_fire`, `he_tile_fire`: white flash core, yellow-orange fireball halo, four spark streaks, and one dark dirt or stone clod at the centre. On he_tile, tan chips are thrown beside the wall in `he_tile_scar`.
  - `he_water_fire`: flash, fireball and sparks, and no clod.
  - `fire_soil_fire` (flame): fire and flash with no clod, as the bar wants.
  - `anti_soil_fire`: a near-total white flash over about 20 of 25 cells, with yellow at the rim. The checker cells at its top left are terrain showing through the light. They match the terrain cells in `anti_soil_scar`, so they are not a layer.
  - No vanilla puff and no blast-mark filth are seen. checks.json also reads 0 Filth_BlastMark on every pad.
- COULD NOT LOOK, motion only: "a fireball that swells and dies", and the flight of the thrown dirt. At tick 1 the fireball is not yet apart from the flash.

## blast_show_crater_scar: PASS

Bar (the judgeable sentence): "A blast on open ground leaves an ugly scar: torn, burnt ground with a dark ragged rim, bigger for a bigger blast."

- `he_soil_scar`: a torn crater pit with a dark, jagged, burnt rim and burnt streaks spraying west.
- `ied_soil_scar`: a larger crater (about 6 cells) with a dark ragged rim and embers in it.
- `anti_soil_scar`: the largest crater (about 15 cells drawn) with a dark ragged rim and embers.
- `fire_soil_scar`: a black, burnt splash scorch with spatter.
- `he_rough_scar` and `he_tile_scar`: dark, ragged scorches on stone and tile.
- The scars grow with the blast: he_soil, then ied_soil, then anti_soil, plainly rising. checks.json reads drawn widths 7, 10 and 20.
- The rest of this bar (days later, rain, cleaning) is not judgeable from these pictures.

## blast_show_scales_with_damage: PASS (fireball and ripple COULD NOT LOOK)

Bar: "A small blast and a big blast side by side: the big one is plainly the bigger show in every part that Explosive Knockback draws: flash, fireball, shake, ripple and scar."

- **Flash:** the he_soil white core spans about 5 of 9 cells, with dim corners. The IED flash, seen on the ten cleared-ground frames because the scene IED frame is partly hidden (see above), whites out nearly all 9x9. The anti flash whites out about 20 of 25 cells. The flash plainly rises with the blast.
- **Scar:** plainly rising, as recorded under the crater bar.
- **Shake:** read by the program, not the picture. Kick he 0.153 < ied 0.205 < anti 0.784.
- **Fireball** (as a separate swelling body) and **ripple:** COULD NOT LOOK, because they are motion and a tick-1 still does not separate them.

## blast_smoke_and_soot_are_ignitions: PASS for the doubling check ("one smoke" COULD NOT LOOK)

Bar: "With Ignition loaded, a blast shows one smoke and one soot. With Ignition absent, the blast still flashes, shakes, scars and throws, and leaves no smoke and no soot."

- **No doubled soot:**
  - The wall beside he_tile wears one soot smudge (`he_tile_scar`). checks.json reads it as RM_IgnitionSoot_Charred.
  - The muffalo by ied_soil carries one dark tint. checks.json reads that EK's own soot is absent.
  - No ground blast shows a second soot mark laid over the EK scar.
- **No doubled smoke:** no doubled smoke is seen in any frame.
- **"One smoke": COULD NOT LOOK.** No still was taken at a moment when smoke would stand. The fire frames are at tick 1, before smoke rises, and the scar frames are at tick 301, after it has cleared. If the grey squares in `ied_soil_fire` are Ignition's smoke, they are still one layer, not two. Their fault is judged under the fire bar.

## Harmless (EMP) and water leave no scar: PASS

- `emp_soil_scar`: plain soil, no mark.
- `he_water_scar`: plain shallow water, no mark.
- checks.json agrees: scars [] on both pads.

## Grey layer

**Yes, in frame `ied_dust_green2_8.png` only.**

- Its top row, crop columns 5 to 7 (three cells), is a flat light-grey rectangle drawn over the flash. A faint yellow streak shows through it, so the rectangle lies over the light.
- In `g2_8_after.png` the same three cells are still a darker grey rectangle with dark specks. So it is a per-cell layer that stays on those cells, not part of the burst.
- Frame 8's yellow block at bottom left is soil terrain showing through the light, not grey. The after frame shows soil there.
- Frames 0 to 7 and 9 have no grey sheet. Their marks are things under the light, tinted yellow, not grey:
  - frame 0: a ground crack line;
  - frame 5: a dotted plant at the left;
  - frame 6: an outlined 1x3-cell object at the top left.
- A pixel probe (cells whose red and green sit at 0xD2 to 0xD9) agreed: 3 grey cells in frame 8, 0 in the others, and 50 in the scene's `ied_soil_fire.png`.

## Strange

- `ied_soil_fire.png`: the grey cell squares, refused above. This is the same kind of flat-grey-over-light look as frame 8, but on about 50 cells, and it does not stay (gone by tick 301).
- `ied_soil_scar.png`: the muffalo is drawn as a flat charcoal silhouette with a heavy black outline and closed eyes. It does not show a muffalo's coat. It may be Ignition's soot tint on a downed animal, but it reads like a blank shape. There is red blood at the crop's right edge.
- `emp_soil_fire.png`: at the EMP moment nothing at all is drawn, not even an EMP flash or ring. No bar asks for one.
- `he_soil`, `he_rough`, `he_tile`, `he_water` and `fire_soil` fire frames use an identical flash. The four spark streaks are in the same place every time, so the flash has no variation between blasts.
- `he_water_fire.png`: no water splash or spray is thrown, only the flash.
- `anti_soil_scar.png`: the ground round the crater is a cell-blocky patchwork of light-grey textured cells and black cells with hard square edges. They read as terrain or burn changes, not as the scar. The same light-grey textured ground surrounds `g2_8_after.png`. A small pawn figure is at the top left.
- `he_soil_scar.png`: the crater pit sits about 1.5 cells east of the blast cell, with the burnt spray to the west.

## Polish

- polish: the flash is one fixed image. Rotating or varying the spark streaks per blast would stop it from looking stamped.
- polish: the he_rough and he_tile scorches are an even dark blot with no darker rim. That is acceptable on stone and tile, which do not tear.
- polish: the stills cannot judge smoke. A capture at about 60 to 120 ticks after the blast would let a judge see "one smoke".
