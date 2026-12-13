KEEP: no

# Art judge record: sc_blast_show, look 8 (fresh judge)

Run judged: `D:\RimTest\data\scratch\scene_runs\20261213T041338_scene_blast_show_Steve2_33300\` (Steve2, session
scn_d147f742a3bc, commit 8cab579a8e60, scene library 0.3.0, contract 55483a7f5099). Brief:
`design/RimMandrake/art_judge_brief.md`. Pads read from contract.json and the header of `scene_blast_show.py`:
he_soil, he_rough, he_tile and he_water are Shell_HighExplosive on Soil, Granite_Rough, TileGranite and WaterShallow;
ied_soil is TrapIED_HighExplosive; fire_soil is Shell_Incendiary; emp_soil is Shell_EMP (not harmful, so outside this
bar); anti_soil is Shell_AntigrainWarhead. I looked at all 8 pads: every _fire, _fireball and _fade shot at full size
(anti_soil at half size, 800 px, plus crops), and every _screen shot enlarged 3 to 4 times with nearest-neighbour
scaling. I glanced at all _scar shots. Scratch: `D:\ClaudeWork\rimmandrake\scratch\judge8\`.

## blast_show_fire_and_flash: REFUSED

Bar: "A harmful blast shows a bright fiery burst: a white flash, a fireball that swells and dies, sparks and thrown
dirt or stone from the ground it hit. A flame blast shows fire without the thrown dirt. Nothing of it is the vanilla
puff or another mod's art."

The brief for this look adds: "any shape, layer, square or tint that is not part of a fiery burst is a flaw".

What passes, on every harmful pad:
- At the blast tick, a white-to-yellow flash with light rays fills the pad.
- At 15 ticks, the fireball is swollen. At 36 ticks it is breaking up and fading. The scar is left at 300 ticks.
- Sparks are thrown out.
- Dirt clods are thrown on soil and stone shards on rough granite and tile. Water throws neither.
- fire_soil shows fire and sparks with no thrown dirt.
- I saw no vanilla puff and no other mod's art in any burst.

The flaw:
- **he_tile: a straight-edged shadow stripe across the fireball. A player sees it in the game's own frame.**
  - Pictures: `he_tile_fireball_screen.png` and `he_tile_fade_screen.png`.
  - Where: a band about one cell wide with straight, parallel edges. It starts at the granite wall cell on the right of
    the fireball, runs down and left through the fireball's centre, and leaves the burst toward the lower-left corner
    of the frame. Outside the burst it continues as a darker stripe on the floor.
  - Measured: inside the band every channel is multiplied by about 0.82. The fireball's white and yellow are capped at
    about (208, 205, x) where the fire on either side reaches 255. The floor goes from (71, 56, 49) to (58, 46, 41).
  - So it is a shadow layer drawn over the burst. Its width, its direction and its start at the wall cell make it, by
    my reading, the sun shadow of the 1x1 granite wall the scene stands at (32,6).
  - A glowing fireball cut by a building's shadow is not part of a fiery burst. Ordinary play reaches this: blasts next
    to walls while the sun is low.
  - The off-screen captures (`he_tile_fireball.png`, `he_tile_fade.png`) do not draw sun shadows, so they cannot show
    this stripe. The game's frame decides.
  - Smallest fix, attainable at the cost of a rerun: draw the burst above the sun-shadow layer, then rerun he_tile at a
    low sun. Today RM_KnockbackBlastFlash, RM_KnockbackBlastFireball and RM_KnockbackBlastSpark use altitudeLayer Gas
    with the MoteGlow shader, in `src/RimMandrake/ExplosiveKnockback/Defs/FleckDefs/RM_KnockbackBlast_Flecks.xml`.
    Raise their altitude layer or their renderQueue.
  - Would pass: the shadow stripe stops at the fireball's edge in both _screen shots.
  - Also check whether the stone shards (MoteOverhead, renderQueue 3160) are darkened inside the band. They sit inside
    it, and I could not separate their pixels at 15 px a cell.
  - Criterion verdict: sound.

What the pictures cannot show, and so decides nothing here:
- **Capture only:** in `ied_soil_fireball.png` and `anti_soil_fade.png`, a disc of another part of the map is drawn over
  the burst. In the antigrain shot, the disc carries smeared green vertical stripes. The scene header names the cause:
  the off-screen capture is handed the screen's image by the air ripple. In `ied_soil_fireball_screen.png` and
  `anti_soil_fade_screen.png`, the game's own frame shows a clean fireball at those moments. A player does not see the
  disc.
- No still image shows motion. "Swells and dies" is read from the 15-tick and 36-tick shots, and both show it on every
  harmful pad.

## Other flaws seen

- **ied_soil: the muffalo.** In every ied_soil shot, the muffalo 3 cells east of the blast is drawn as a dark,
  near-black dome with a black outline in the captures, and dark red-brown in the game's frames. It does not look like
  a muffalo's coat. In `ied_soil_fire.png` it shows only as a faint outline inside the flash. It is not part of the
  burst, and I cannot tell its cause from the pictures.
- **emp_soil: the two kinds of picture disagree.**
  - The game's frames (`emp_soil_fireball_screen.png`, `emp_soil_fade_screen.png`) are mostly covered by a large
    grey-white billowing cloud.
  - The off-screen captures of the same moments show bare soil, with no EMP effect at all.
  - EMP is outside this bar, which covers harmful blasts. Still, the capture is blind to whatever the player sees
    there.
- **anti_soil: dark rectangles on the ground.** Cell-aligned dark rectangles with stepped edges lie on the ground left
  of the burst and below the plant, in all four antigrain shots and in both kinds of picture. Their look fits the cell
  tint that the header says the scene holds off. They lie under the fireball and do not cross it. They are environment,
  not this mod's burst.
- **Scars:** I saw no flaw.
  - he_soil, ied_soil and anti_soil show craters.
  - he_rough, he_tile and fire_soil show scorches.
  - he_water and emp_soil show none.
  - None of them is vanilla's blast mark. The small embers still glowing at 300 ticks are fine.

## Polish

- polish: in the 36-tick fade, part of the fireball turns khaki or olive in both kinds of picture. Measured hue is
  39-48 degrees, saturation about 0.6, value about 0.6. It is most visible in the upper-right lobe of `he_rough_fade`
  and its _screen shot, and also at the upper left of he_soil and the lower left of ied_soil. It reads a little green
  beside the orange. A cooling fireball would read better dark red, then smoke grey.
- polish: at play zoom, the thrown dirt and stones read as flat dark discs lying on top of the fireball, not lit by it
  (ied_soil and anti_soil _screen shots).
- polish: the antigrain's stones stay in a tight knot about 2 cells wide at the blast point, in `anti_soil_fireball` and
  its _screen shot. Their throw does not scale with the 14.9-cell blast.
- polish: in fire_soil and anti_soil, the fireball's centre sits 1 to 2 cells off the blast point.
- polish: in he_tile, the granite wall cell shows through the translucent fire as a lighter square, with a thin dark
  edge in the captures. This is a real object under the burst, not a foreign shape.
