KEEP: no

# Art judge record: sc_blast_show, look 6 (fresh judge)

Run judged: `D:\RimTest\data\scratch\scene_runs\20261213T034052_scene_blast_show_Steve2_788\` (session scn_a19f19a41463,
32 captures at 64 px a cell; 9 x 9-cell frames, anti_soil 25 x 25). Pads read from `scene_blast_show.py` lines 1-110:
ied_soil = TrapIED_HighExplosive (Bomb 3.9) on Soil; he_soil / he_rough / he_tile / he_water = Shell_HighExplosive
(Bomb 2.9) on Soil / Granite_Rough / TileGranite / WaterShallow; fire_soil = Shell_Incendiary (Flame 2.9); emp_soil =
Shell_EMP (harms nobody, vanilla look); anti_soil = Shell_AntigrainWarhead (BombSuper 14.9). Every _fire, _fireball
and _fade picture was viewed at full size (anti_soil at 1200 px plus full-size crops); crops are under
`D:\ClaudeWork\rimmandrake\scratch\judge6\`.

## blast_show_fire_and_flash: REFUSED

The bar: "A harmful blast shows a bright fiery burst: a white flash, a fireball that swells and dies, sparks and
thrown dirt or stone from the ground it hit. A flame blast shows fire without the thrown dirt. Nothing of it is the
vanilla puff or another mod's art."

What passes: he_soil, he_rough, he_tile, he_water and fire_soil each read as the bar asks across fire -> fireball ->
fade: a white-hot flash with yellow rays at the blast tick; a swollen orange-yellow fireball at 15 ticks with sparks and
our thrown matter (brown dirt lumps on soil, grey stone shards on rough granite and on tile, none on water); at 36 ticks
a larger, dimmer, fraying fireball; gone by the scar shot. fire_soil throws no dirt, as the bar asks. emp_soil shows no
burst, which is right for a blast that harms nobody. No vanilla grey puff and no other mod's art is drawn in the burst
on these five pads.

The flaws (a foreign layer drawn over the burst, which the bar's "nothing of it is ... another mod's art" and the
user's look rule "any shape, layer, square or tint that is not part of a fiery burst" both exclude):

1. `ied_soil_fireball.png` (tick 16): a round disc about 7.5 cells wide, centred on the blast (px ~45-520 x ~40-525),
   in which the ground is replaced by large blocky cell-sized patches of other colours (dark brown, grey-green, a dark
   square with a small black object at lower left, a grey-green square at lower centre) that match nothing on the
   soil pad. Inside it the fireball is not seen swollen: only a ~1-cell yellow core shows, with the thrown lumps over
   it. The IED's sequence therefore shows flash -> (foreign disc) -> full fireball at 36 ticks; the swell is not shown.
2. `anti_soil_fireball.png` (tick 15): the same kind of disc, about 7.5 cells wide at the centre of the burst
   (full-size px ~557-1043): flat brown ground with vertical smeared brown/black streaks, a white hole at the centre,
   and an orange creature at its upper right edge. The fireball shows only as a ring outside it.
3. `anti_soil_fade.png` (tick 36): the disc has grown to about 18 cells (full-size px ~220-1380) and covers almost all
   of the burst. Inside: another stretch of map (brown soil, a dark crater at upper left, black wall-like cell
   fragments, mushroom-like creatures at the right), long vertical smear streaks in the lower half, and horizontal
   purple / teal / orange smear bands at the right (crop `anti_fade_streak.png`). The dying fireball is visible only
   as a pale fringe round the disc.

What a player would see, and what a still cannot show:
- Seen in these pictures, for certain: the three frames above carry a non-fiery disc of foreign, smeared image over the
  burst. As pictures for this bar they fail; the IED's and the antigrain's "fireball that swells and dies" is not
  shown.
- Not provable from a still, and likely a fault of the capture, not of the game: the disc's size and lifetime match
  the air ripple fleck `RM_KnockbackBlastRipple` (MoteLow, shader `MoteLargeDistortionWave`, which samples a screen
  grab; life = 2 x radius / 30 cells a second, about 16 ticks for the IED, so it shows at the IED's 16-tick shot and
  not at the 2.9-cell shells' 15-tick shots, and 1 s for the antigrain). The content inside it (another map area,
  clamped edge smears) is what a grab-pass shader shows when the off-screen capture (`jawa/artboard_capture`) borrows
  the main screen's grab texture. On the player's screen the grab is the real view, so the player would most likely
  see the real ground and fireball, distorted. This record cannot confirm that; it is the wrong-test half of the
  refusal: the instrument cannot draw this bar where the ripple lies.
- Smallest fix toward a pass: take the _fireball and _fade shots for the ied_soil and anti_soil pads on screen
  (rimworld/jump_camera_to_cell and a screen capture, as the scene header already allows for the _fire shot), or take
  them with `showAirRipple` held off for those two shots and judge the ripple on its own bar with on-screen frames.
  One on-screen antigrain frame at ~15 ticks also settles whether a player sees anything like the disc. Attainable:
  yes; cost: one scene rerun. Criterion verdict: sound (the bar is drawable; five pads already meet it).
- Not fixed in this run: my verdict must stay independent of the pictures I judge, and this brief forbids commits;
  the scene change and rerun are owed to the launching window.

## Other flaws seen

- `anti_soil_scar.png` (and the edges of all four anti_soil shots): the 20-cell brown soil crater lies on grey,
  fibre-textured station ground, because the pad's soil is 9 x 9 cells and the crater is 20 wide; a pale-blue hex-tile
  patch sits in the top-right corner of every anti_soil frame. Scene staging, not mod art; a crater of soil on
  non-soil ground reads wrong at its rim.
- `he_tile_*.png`: the one-cell granite wall watcher two cells east of centre (px 384-448 x 256-320) is drawn as a dark
  hollow box in every shot and shows through the flash and the additive fireball as a square. It is the scene's
  watcher, painted RM_IgnitionSoot_Charred per checks.json; not part of the burst, not a mod-art flaw.
- `ied_soil_scar.png`: the muffalo watcher (top right) is drawn almost black-blue with a black keyline; I did not check
  why (vanilla muffalo art or a burnt state). Not this bar.
- Scars otherwise look right: craters on he_soil and ied_soil, scorches on he_rough, he_tile and fire_soil, nothing on
  he_water and emp_soil.

## Polish

- polish: the thrown dirt lumps on soil (he_soil_fireball, ied_soil_fade) are of one size and evenly spread over the
  fireball, so they read a little like stickers rather than a spray.
- polish: dying fireball lobes take a cool cyan / olive cast (fire_soil_fade left lobe, ied_soil_fade and
  he_tile_fade upper right) that reads slightly sickly rather than as smoke-darkened fire.
- polish: at the blast tick the shell or IED body is still drawn small and dark at the centre of every _fire shot,
  over the white flash (one tick only).
- polish: he_water shows no splash; the bar asks for none.
- polish: emp_soil's vanilla look is barely visible in the capture (the _fire shot is only a little lighter).
