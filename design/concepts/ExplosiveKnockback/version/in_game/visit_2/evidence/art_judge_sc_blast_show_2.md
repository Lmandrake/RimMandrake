KEEP: no

# Art judge record: sc_blast_show, second blind judge

- Judge: claude-opus-5-5. This is a fresh blind look. I did not read the earlier judge record.
- Pictures: every PNG in `D:\RimTest\data\scratch\scene_runs\20261213T005906_scene_blast_show_Steve2_40356\` (16 crops, 64 px per cell; anti_soil is 25x25 cells, the others are 9x9). I looked at each one at full size.
- State reads: `checks.json` (27 rows, all PASS) and `contract.json` from the same folder. Ignition is loaded (the traces show `RimMandrakeIgnition` with `file_holds_loaded: true`).
- Brief: `design/RimMandrake/art_judge_brief.md`. I refuse flaws only. Polish goes in one line each and blocks nothing.

## blast_show_fire_and_flash: REFUSED

Bar quote: "A harmful blast shows a bright fiery burst: a white flash, a fireball that swells and dies, sparks and thrown dirt or stone from the ground it hit."

- he_soil_fire.png, he_rough_fire.png, he_tile_fire.png, he_water_fire.png: PASS.
  - Each shows a pure white core (mean RGB about 248 to 255).
  - Around the core is a yellow fireball (saturation about 30 to 41) that darkens to orange-brown at the crop corners.
  - Five long spark streaks show.
  - One chunk sits at the centre, and it matches the ground: a brown clod on soil, a grey shard on rough stone, a light fragment on tile.
  - On water there is no chunk, which is right because water has no dirt to throw.
- fire_soil_fire.png: PASS. Bar quote: "A flame blast shows fire without the thrown dirt." It has the same fiery white and yellow burst, and no chunk.
- anti_soil_fire.png: PASS for the white flash and the fireball.
  - All 25x25 cells are white, with yellow at the crop edges, and a small orange starburst sits at the centre.
  - Inside the whiteout I cannot pick out sparks or thrown dirt. See Strange.
- **ied_soil_fire.png: REFUSED.**
  - What I saw: the whole burst is a flat, neutral light grey. The centre is about RGB 211,211,211 and a ring 3 cells out is about 214,215,214, with saturation 2 to 3.
  - There is no white core and no orange or yellow fireball body. Fiery colour shows only as pale yellow at the crop corners.
  - The spark streaks are barely visible, and only after a contrast stretch. Under that stretch, the same flash art as the HE pads (streaks and a ragged star) lies beneath a grey layer.
  - That grey layer is drawn above the flash and the ground, but below the muffalo, which is the brightest thing in the frame at about 250. So it is not a screen-wide overlay.
  - The IED is the bigger blast, yet beside the smaller shell in he_soil_fire.png its burst reads as a grey wash, not "a bright fiery burst: a white flash, a fireball".
  - I cannot tell from the pictures what the grey layer is. It could be a vanilla blast puff drawn over our flash (the bar says "Nothing of it is the vanilla puff"), it could be smoke drawn above the flash, or it could be something about this capture. This was the first blast of the run, at game tick 1.
  - What would pass: an IED (or another large HE blast) fire frame with a white core and visible fireball colour, like the HE pads.
  - Smallest step: capture the IED fire frame again after the scene has run for some ticks. If the grey stays, find the layer that is drawn over the flash for this blast and remove it or move it below the flash.
  - Is the bar itself sound? Yes. Every other harmful pad meets it with the same art.
- "Nothing of it is the vanilla puff or another mod's art": on the HE, flame and antigrain pads I see no grey vanilla-style puffs. On the IED pad I cannot rule it out (above).
- checks.json: V_NO_VANILLA reads 0 Filth_BlastMark on every pad. That covers the vanilla scorch mark, not the vanilla puff.

## blast_show_crater_scar: PASS

Bar quote (the part a picture can show): "A blast on open ground leaves an ugly scar: torn, burnt ground with a dark ragged rim, bigger for a bigger blast."

- he_soil_scar.png: a torn bowl of brown earth with a dark, scalloped, ragged rim and a grey-white ejecta spray to the west. It is ugly and reads as a crater. The bowl sits about 1 cell east of the blast centre, with the spray thrown west.
- ied_soil_scar.png: a larger crater, about 7 to 8 cells across. It has a dark, torn floor, a ragged dark rim, a dust fringe and a few glowing embers.
- anti_soil_scar.png: a much larger crater, about 14 cells of dark torn floor and about 17 cells including the spray. It has a ragged dark rim and embers.
- Size order he_soil < ied_soil < anti_soil is plain to the eye. checks.json V_SCAR_SIZE agrees: drawn widths 7, 10, 20.
- fire_soil_scar.png: a burnt splatter scorch, dark and ragged, with embers and no crater bowl. That fits a flame blast.
- he_rough_scar.png and he_tile_scar.png: a burnt, dark, ragged star scorch, with no bowl on stone or floor. Its outermost fringe is pale ash, not dark. The dark ragged band is still there just inside it, so this passes. See Polish.
- emp_soil_scar.png: plain soil, no scar. PASS for "Harmless blasts (EMP) ... should leave no scar."
- he_water_scar.png: water, no scar from the blast. PASS for "water should leave no scar." checks.json agrees: scars [] for he_water and emp_soil.

## blast_show_scales_with_damage: PASS

Bar quote: "A small blast and a big blast side by side: the big one is plainly the bigger show in every part that Explosive Knockback draws: flash, fireball, shake, ripple and scar."

- he_soil (small) against anti_soil (big):
  - Flash: about 5 cells of white against all 25x25 cells white.
  - Fireball: the yellow body reaches about the 9-cell crop edge against about the 25-cell crop edge.
  - Scar: 7 against 20 by the read, and the pictures show the same.
  - The big blast is plainly the bigger show in every part a still picture can show.
- Shake: from the program. checks.json V_SHAKE_SIZE reads kick 0.153 (he_soil) < 0.784 (anti_soil).
- Ripple: a screen distortion cannot be seen in a still crop. I did not judge it from the pictures, and the brief limits me to what a picture can show.
- ied_soil (middle) against he_soil:
  - The scar is plainly bigger.
  - The flash reaches further: the IED corners are bright yellow, about RGB 214,207,110, against orange-brown ground at the HE corners, about 166,120,84.
  - Its fireball colour is hidden under the grey layer refused above. That is the same root fault, and I count it once, under the fire bar.

## blast_smoke_and_soot_are_ignitions: PASS (as scoped: no doubled smoke, no doubled soot)

Bar quote: "With Ignition loaded, a blast shows one smoke and one soot."

- Doubled smoke: no picture shows two smoke layers or two stacked smoke clouds.
  - In anti_soil_scar.png the soft dark bands are the long shadows of tall plants (one runs from the pitcher plant at the east edge). They are not smoke.
  - A single smoke is also not clearly visible in any still. At +1 tick the flash hides it, and at +300 ticks none is left in the crops.
  - The one candidate is the grey layer over the IED flash. If that is Ignition's smoke, it is one layer, not two, but it is drawn over the flash (refused above as a fire-and-flash fault).
- Doubled soot:
  - The wall cell beside he_tile is one dark coat in he_tile_scar.png, with no second overlay. checks.json V_NO_SOOT_THING reads that the wall wears RM_IgnitionSoot_Charred, not RM_FE_Charred.
  - The ground scorches on he_rough and he_tile are the same single-layer mark, with no extra soot filth stacked on them.
  - The muffalo by ied_soil carries no RM_KnockbackSoot (V_NO_SOOT_PAWN).

## Strange

- ied_soil_fire.png: the flat neutral grey layer over the flash (see the refusal). The muffalo is drawn above it and lit bright yellow. In ied_soil_scar.png a dark grey, outlined body sits at the south-east crop edge. It is likely the muffalo after the knockback. I could not identify it for sure.
- anti_soil_fire.png:
  - Four hard-edged grey cell squares sit inside the white flash, under a lit plant at the north-west: a 3-cell row plus 1 cell below it.
  - These cells are unlit while all around them is white.
  - In anti_soil_scar.png the plant is gone and the cells are plain soil.
  - The cause cannot be read from the picture.
- anti_soil_fire.png: at +1 tick the antigrain flash is pure white over all 25x25 cells (RGB 255, saturation 0). Sparks and thrown dirt cannot be read in it. A frame some ticks later would be needed to see them.
- emp_soil_fire.png: at +1 tick the EMP blast shows nothing at all, only slightly lighter ground. There is not even a blue EMP flash. No bar asks for one.
- he_water_fire.png and he_water_scar.png: a small sand patch with a dark round hole sits about 3 cells north of the blast, near cell (61,29). It is already there in the fire frame, so it was there before this blast. I could not identify it.
- fire_soil_scar.png and fire_soil_fire.png: a green, glowing, slimy thing with a heavy black outline sits at the south crop edge near cell (25,22). It is another mod's or a vanilla thing, not Explosive Knockback's.
- anti_soil_scar.png: under the pitcher plant at the east edge there is a hard-edged dark cell-box, plus a long diagonal shadow. It is not Explosive Knockback's.

## Polish

- polish: he_rough_scar.png and he_tile_scar.png. The scorch's outermost fringe is a pale ash halo that reads a little like a light outline around the dark star. A soft dark-to-ground fade would sit better with the "dark ragged rim" wording.
- polish: he_soil_scar.png. The crater bowl sits about 1 cell east of the blast centre, with the spray all to the west. It reads as an angled impact, which is fine for a mortar shell. A centred bowl would line up with the blast cell.
