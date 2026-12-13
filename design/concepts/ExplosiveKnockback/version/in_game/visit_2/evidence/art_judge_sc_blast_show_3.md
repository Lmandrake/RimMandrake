KEEP: no

# Art judge record: sc_blast_show, look 3 (fresh, blind judge)

- Judge: claude-opus-5-5, fresh. No contact with the maker or with any earlier judge. Earlier judge records were not read.
- Brief: `design/RimMandrake/art_judge_brief.md`. The bars come from the launching brief, word for word. A judge refuses flaws, not polish.
- Run: `D:\RimTest\data\scratch\scene_runs\20261213T013319_scene_blast_show_Steve2_6968\` (game Steve2). The pictures are all 16 pad PNGs (`<pad>_fire.png` at blast +1 tick, `<pad>_scar.png` at +300 ticks), plus `checks.json` and `contract.json`.
- Extra pictures: `D:\RimTest\data\scratch\ied_dust_green_0.png` to `ied_dust_green_9.png` (ten IED fire frames).
- Judge crops: `D:\ClaudeWork\rimmandrake\judge_blast3\`. These are fire|scar pairs, the antigrain fire and scar at 1200 px, a full-resolution zoom of the antigrain scar with the section lines x=102 and z=33|34 drawn in, a zoom of the scorch rim, and a contact sheet of the ten IED frames.
- Every picture named in the brief was viewed. No picture is COULD NOT LOOK. Two parts of two bars cannot be shown by any still taken at these two moments. They are marked COULD NOT LOOK below.

## blast_show_fire_and_flash: PASS

Bar: "A harmful blast shows a bright fiery burst: a white flash, a fireball that swells and dies, sparks and thrown dirt or stone from the ground it hit. A flame blast shows fire without the thrown dirt. Nothing of it is the vanilla puff or another mod's art."

- he_soil_fire, he_rough_fire, he_tile_fire and he_water_fire show a white-hot core and a yellow-orange fireball that fades to the ground at the crop edge. Each shows four long white spark streaks.
- A small chunk of thrown ground sits at the centre, and it matches the ground hit:
  - he_soil: a dark soil lump with a glowing core;
  - he_rough: a stone shard;
  - he_tile: a tile-coloured shard with orange cracks.
- he_water shows no chunk. That fits water, which has no dirt to throw.
- ied_soil_fire and anti_soil_fire: the flash washes the whole crop white (9x9 and 25x25), with a glowing chunk at the centre. The IED frames ied_dust_green_0 to 9 show the same, and a chunk is present in 8 of 10 (see Strange).
- fire_soil_fire, the flame blast, shows the fiery burst with no chunk of thrown dirt, as the bar asks.
- No frame shows the vanilla grey or orange puff ring. checks.json reads 0 `Filth_BlastMark` on every pad.
- "a fireball that swells and dies": one still at +1 tick cannot show the swell and the death. That part is COULD NOT LOOK from these pictures. What a still can show, a fireball, is present.

## blast_show_crater_scar: REFUSED

Bar (the judgeable first sentence): "A blast on open ground leaves an ugly scar: torn, burnt ground with a dark ragged rim, bigger for a bigger blast."

- Passes on the crater pads.
  - he_soil_scar: a torn bowl of soil with a dark, scalloped, ragged rim and ejecta rays.
  - ied_soil_scar: the same, wider, with embers.
  - anti_soil_scar: the same, widest, about 13 to 16 cells drawn.
  - All three are torn, burnt and dark-rimmed, and they rise in size.
  - The antigrain crater runs across the section line x=102 and the z=33|34 boundary with no cut (zoom `anti_scar_zoom.png`).
- Fails on the scorch pads on open ground: he_rough_scar (HE shell on rough stone) and fire_soil_scar (flame blast on soil).
  - Failing words: "torn, burnt ground with a dark ragged rim".
  - What is seen: a flat, dark, star-shaped burn whose outer ragged edge is a PALE ash-grey to near-white fringe. The fringe is lighter than the ground around it, both on the brown soil and on the dark grey stone.
  - So the rim reads light, not dark. On rough stone the pale band is the strongest edge in the picture and reads as a light outline.
  - The ground is not torn: no bowl, no lifted earth. See `scorch_rim_zoom.png`: the fire_soil and he_rough rims side by side at 2x.
  - he_tile_scar carries the same scorch, but it is a built floor beside a wall, not open ground. It is not counted against the bar.
- Would pass: every scar of a blast on open ground ends in a dark, ragged, charred edge. A scorch may stay flat, but its outermost edge is darker than the ground, not paler.
- Smallest fix: darken the outer fringe of the `RM_KnockbackBlastScorch_*` texture to char or soot. If wanted, a thin pale ash band may stay inside a dark ragged edge. This is attainable by a texture rerun with no code change.
- On the criterion itself: it is sound for craters. For the scorch kind it is ambiguous. If the user means "flame or hard-ground scars may be flat with a pale ash fringe", the bar's words do not say so yet, and a criteria fixer should add that. As written, "a dark ragged rim" is not kept on two open-ground pads.

## blast_show_scales_with_damage: PASS (ripple part COULD NOT LOOK)

Bar: "A small blast and a big blast side by side: the big one is plainly the bigger show in every part that Explosive Knockback draws: flash, fireball, shake, ripple and scar."

- Flash and fireball:
  - he_soil_fire: the white core spans about 6 of 9 cells, with dark ground still showing at the corners.
  - ied_soil_fire and ied_dust_green_*: the white fills the whole 9x9 crop.
  - anti_soil_fire: white fills the whole 25x25 crop.
  - The big one is plainly bigger.
- Scar: the crater rises in step, he_soil < ied_soil < anti_soil. Drawn widths in checks.json are 7, 10 and 20, and they are visibly rising in the pictures.
- Shake, read by the program and not by the picture: kick 0.1526 (he_soil) < 0.2053 (ied) < 0.7842 (anti), all PASS in checks.json.
- Ripple: no still at +1 tick shows a ripple or distortion ring on any pad. That part is COULD NOT LOOK from these pictures. It needs a frame a few ticks later, or a human watching.

## blast_smoke_and_soot_are_ignitions: PASS on doubling ("one smoke" COULD NOT LOOK)

Bar: "With Ignition loaded, a blast shows one smoke and one soot. With Ignition absent, the blast still flashes, shakes, scars and throws, and leaves no smoke and no soot." Ignition is loaded.

- No picture shows doubled smoke or doubled soot.
  - he_tile_scar: the wall cell is darkened once, as a single charred block. checks.json reads `RM_IgnitionSoot_Charred` on it, not `RM_FE_Charred`.
  - ied_soil_scar: the muffalo shows one dark tint. checks.json reads no `RM_KnockbackSoot` on it.
  - No second soot decal lies over any scar.
- Smoke: no smoke column or puff is visible in any frame, either at +1 tick (white flash) or at +300 ticks (clear ground). So "one smoke" cannot be confirmed present from these pictures: COULD NOT LOOK. It is not seen doubled.

## Harmless (EMP) and water leave no scar: PASS

- emp_soil_scar: plain soil, no scar. checks.json: scars [].
- he_water_scar: plain shallow water, no scar. checks.json: scars [].

## Strange

- The burst is the same picture every time. The four spark streaks sit at identical positions (top-left, top-right, left and lower-right) on he_soil, he_rough, he_tile, he_water and fire_soil, and the IED frames share the same top-right streak. No rotation and no variation between blasts.
- The scorch scar is the same shape, at the same rotation, with the same ember dots and the same small pale oval, on he_rough, he_tile and fire_soil.
- ied_dust_green_0 and ied_dust_green_1 show no thrown chunk at all. The other 8 IED frames and every scene pad show one.
- Under the white flash, cell-aligned hard-edged boxes and thin orange or yellow outlines show through. Examples:
  - the lighter top-left cell of ied_soil_fire;
  - the stepped blocks at the edges of anti_soil_fire;
  - the outlined boxes in ied_dust_green_4 to 7.
  They look like terrain or building edges beneath an additive flash. The flash is not a smooth burst there.
- emp_soil_fire shows no EMP visual at all at +1 tick, only a slightly lighter frame than emp_soil_scar. Two pale smudges about a cell wide show at the left and right crop edges in both EMP frames. No bar covers an EMP show.
- The he_tile "wall" is drawn as a single one-cell dark square with a lighter border, not a linked wall.
- The he_soil crater sits about one cell right of the blast cell, and its ejecta runs to the left.

## Polish

- polish: the white flash saturates the whole crop on the IED and antigrain blasts. The fireball's edge and the thrown chunk's ground colour are lost in the white, and a little more yellow-orange body would read better at play zoom.
- polish: give each blast and each scorch a random rotation or variant so that neighbouring blasts do not look stamped.
