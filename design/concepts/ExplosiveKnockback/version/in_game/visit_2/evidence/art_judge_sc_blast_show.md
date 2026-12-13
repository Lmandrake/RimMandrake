KEEP: no

# Art judge record: sc_blast_show (Explosive Knockback, in-game visit 2)

- Judge: a fresh art judge (claude-opus-5-5). It did not make this work. One full look.
- Rules: `design/RimMandrake/art_judge_brief.md` (a judge refuses flaws, not polish).
- Captures: `D:\RimTest\data\scratch\scene_runs\20261213T001340_scene_blast_show_Steve2_38248\` (16 PNGs, plus checks.json, contract.json). Game Steve2, session scn_375133f008e6, scene commit 22ed82eb.
- Scale: the 9x9-cell crops are 576 px, so 64 px a cell. The anti_soil crops are 25x25 cells in 1600 px, so 64 px a cell; I viewed them downscaled to 1000 px, so 40 px a cell.
- Timing: each `_fire` capture is 1 tick after its blast. Each `_scar` capture is 300 ticks later.

## blast_show_fire_and_flash: PASS

Bar: "A harmful blast shows a bright fiery burst: a white flash, a fireball that swells and dies, sparks and thrown dirt or stone from the ground it hit. A flame blast shows fire without the thrown dirt. Nothing of it is the vanilla puff or another mod's art."

- **he_soil_fire, he_rough_fire, he_tile_fire, he_water_fire, ied_soil_fire:**
  - Each shows a white-hot core inside a yellow-orange fiery burst that fills the 9x9 crop.
  - Each shows bright spark streaks that fly outward.
- **Thrown matter:** at the blast centre sits a small glowing piece that matches the ground it hit:
  - he_soil: a dark dirt clod with a glowing core;
  - he_rough: a glowing stone chunk;
  - he_tile: a glowing tile shard;
  - ied_soil: a burst of rock;
  - he_water: none, which is right for water.
- **fire_soil_fire:** the same fiery burst and sparks, with no thrown piece at the centre. This keeps the "fire without the thrown dirt" promise.
- **Vanilla or other art:** I saw no vanilla blast puff (no brown dust cloud) and no art from another mod in any `_fire` frame. checks.json agrees: V_NO_VANILLA shows 0 Filth_BlastMark on every pad.
- **Parts a still cannot show:** "swells and dies" is motion. One still per blast cannot show it, so this is out of scope for these pictures and is not a refusal.

## blast_show_crater_scar: REFUSED

Bar: "A blast on open ground leaves an ugly scar: torn, burnt ground with a dark ragged rim, bigger for a bigger blast."

The refused words: "a dark ragged rim". The two scars below have a rim that is a ruler-straight line, and they lose part of their area at that line.

- **he_tile_scar.png:**
  - The scorch ends on a hard vertical straight edge at x=320 px, which is map x=51. That line runs through the blast's own centre column (the journal puts the scar at [50,26]), so the right half of the scorch is missing.
  - Right of the edge is a dimmer band exactly one cell wide (x 320 to 384 px). It also has straight sides. After it, nothing is drawn.
  - Zoom: `D:\ClaudeWork\rimmandrake\judge_blast_show\tile_scar_zoom.png`.
- **anti_soil_scar.png:**
  - The 20-wide crater (journal [100,40]) is cut off by a hard vertical straight edge at map x=102, which is 896 px in the 1600 px image. About half of the crater on the right is missing. Plain soil starts right at the cut line.
  - The crater's dark body also stops at about map y=34 (about 1216 px). Below that line only a thin brown wash shows.
  - Zoom: `D:\ClaudeWork\rimmandrake\judge_blast_show\anti_bottom.png`.
- **Likely cause (my inference, not tested):**
  - Both cut lines lie exactly on multiples of 17 cells (x=51 and x=102, and y=34 for anti). 17 cells is RimWorld's map-section size. So it looks like the scar is drawn only inside the map section that holds its centre, and the neighbouring section draws nothing or only a strip.
  - All five whole scars lie entirely inside one section:
    - he_soil: 7-wide at x 23 to 29;
    - he_rough: x 35 to 41;
    - fire_soil: y 41 to 47;
    - ied_soil: x 69 to 79;
    - he_water: no scar.
  - The two cut scars are the two that cross a section line. This means any blast near a section line in ordinary play will hit the fault. The biggest blasts will hit it most often, because a 20-wide scar almost always crosses a line.
- **The scars that hold the promise:**
  - he_soil_scar: a torn crater with a dark ragged rim and burnt streaks thrown out from it.
  - ied_soil_scar: a large torn crater, a dark ragged rim and embers.
  - he_rough_scar and fire_soil_scar: ragged dark scorch marks.
  - The surviving parts of the anti crater are also torn and burnt.
- **Scale:** the size order is right, judged by eye: he_soil about 5 cells, ied_soil about 7 cells, and anti about 13 cells tall even though it is cut. checks.json agrees (V_SCAR_SIZE: drawn widths 7, 10, 20).
- **What would pass:** the scar is drawn whole across section lines. A re-capture of he_tile and anti_soil would then show a whole ragged rim.
- **Smallest fix:** draw the scar so that it does not clip at its section, or print it into every section that it overlaps. Then re-run sc_blast_show. Attainable: yes; cost: one code fix and one re-run.
- **Is the bar sound?** Yes: a ragged rim is drawable, and five of the seven scars already show one.
- **Not fixed here:** the brief told me to edit no other file and to commit nothing. The finding passes test 1 (ordinary play reaches it), so the parent owes the ticket.

## blast_show_scales_with_damage: PASS (for flash and scar)

Bar: "A small blast and a big blast side by side: the big one is plainly the bigger show in every part that Explosive Knockback draws: flash, fireball, shake, ripple and scar."

- **Flash:**
  - The he_soil flash fills its 9x9 crop, with a white core. I measured the share of near-white pixels (sum > 720): 0.34.
  - The ied_soil flash is whiter over more of the same 9x9 crop (0.60).
  - The anti_soil flash turns the whole 25x25-cell crop white.
  - So the big blast is plainly the bigger flash.
- **Scar:** he_soil < ied_soil < anti_soil by eye, as described under crater_scar above.
- **Shake:** the program read it, not the picture. V_SHAKE_SIZE: kick 0.153 (he) < 0.784 (anti).
- **Fireball:** COULD NOT LOOK at size. In the 9x9 crops the burst runs past the crop edge for both he and ied. In anti_soil_fire the flash whites out the whole frame, so I cannot see a fireball apart from the flash.
- **Ripple:** a ripple is a moving distortion. A still cannot show it, so it is out of scope for these pictures.

## blast_smoke_and_soot_are_ignitions: PASS (no doubling seen)

Bar: "With Ignition loaded, a blast shows one smoke and one soot."

- **Soot, not doubled:**
  - No picture shows doubled soot. That means no second dark layer over a scar, and no second char on the wall or on the muffalo.
  - The program read the wall by he_tile as wearing RM_IgnitionSoot_Charred (Ignition's), not RM_FE_Charred (V_NO_SOOT_THING).
  - The muffalo by ied_soil does not carry RM_KnockbackSoot (V_NO_SOOT_PAWN).
- **Smoke:** COULD NOT LOOK at "one smoke".
  - No frame shows any smoke at all, so I see neither one smoke nor two.
  - The `_fire` frames are at blast + 1 tick and are whited out by the flash. The `_scar` frames are at blast + 300 ticks and show none.
  - So nothing suggests doubled smoke, but these pictures do not show that one smoke appears.

## Harmless (EMP) and water leave no scar: PASS

- **emp_soil_scar.png:** plain soil, with no mark.
- **emp_soil_fire.png:** plain soil, with no fiery burst. This is right for a harmless blast.
- **he_water_scar.png:** plain grey water, with no mark.
- checks.json agrees: V_SCAR_KIND shows "scars [], want none" for both pads.

## Strange

- **he_tile wall:** in he_tile_scar.png and he_tile_fire.png, the wall beside the pad, one cell at about map (52,26), draws as a small dark recessed square. It reads as a hole in the floor, not a wall. The scene probably built a single loose wall cell. This is a staging look, not a mod fault, but it makes the "soot on the wall" part hard to see.
- **anti_soil ground:** the anti_soil pad is mostly a grey ground with a white vein network, with square cell-shaped patches of soil and rough stone. It does not read as plain soil. I could not tell whether this is the map's own terrain or something that a blast or Ignition changed, because the `_fire` frame is all white.
- **ied muffalo:** in ied_soil_scar.png the muffalo by the pad draws as a solid black silhouette with a black keyline, with blood beside it. The program read no RM_KnockbackSoot on it, so the black is something else (a corpse look, or Ignition's char). There is only one layer, not doubled.
- **anti_soil_fire.png:** it is a pure white frame except a small yellow star at the centre. At blast + 1 tick, the biggest blast shows nothing but the flash. This is not a fault under the bar, but this frame gives the user nothing to see.

## Polish

- polish: the centre ground pieces (clod, chunk, shard) are small, hard-edged stickers inside a soft flash, about 0.5 cell at blast + 1 tick. A later frame would show whether they really fly out.
- polish: the he_rough and fire_soil scorch marks carry a pale grey fringe around their dark ragged edge, which reads a little like an outline.
- polish: the he_soil crater is one-sided: a rim on the right and streaks to the left. It reads as an oblique hit, which may be intended.
- polish: he_soil_fire, he_rough_fire and fire_soil_fire are near-identical apart from the centre piece (mean pixel difference 6 to 7 out of 255). Nothing in the burst itself tells the grounds apart at blast + 1 tick.
