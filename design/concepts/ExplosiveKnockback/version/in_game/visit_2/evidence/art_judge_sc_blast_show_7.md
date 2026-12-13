KEEP: no

# Art judge record: sc_blast_show, look 7 (fresh judge)

Run judged: `D:\RimTest\data\scratch\scene_runs\20261213T035220_scene_blast_show_Steve2_40356\` (session scn_cc0eedad3c02; contract-55483a7f5099; checks.json all PASS). Pads read from the scene header: he_soil, he_rough, he_tile, he_water are Shell_HighExplosive (Bomb, r 2.9) on Soil, Granite_Rough, TileGranite and WaterShallow; ied_soil is TrapIED_HighExplosive (Bomb, r 3.9); fire_soil is Shell_Incendiary (Flame, r 2.9); emp_soil is Shell_EMP (not harmful: the vanilla look, outside this bar); anti_soil is Shell_AntigrainWarhead (BombSuper, r 14.9).

I looked at every _fire, _fireball, _fade and _screen picture at full size, and read each pad as one sequence. To compare the two kinds of picture, I scaled the 64 px/cell captures down to the game frame's 15 px/cell. Crops are in `D:\ClaudeWork\rimmandrake\scratch\judge7\v\`.

## blast_show_fire_and_flash: REFUSED

Bar: "A harmful blast shows a bright fiery burst: a white flash, a fireball that swells and dies, sparks and thrown dirt or stone from the ground it hit. A flame blast shows fire without the thrown dirt. Nothing of it is the vanilla puff or another mod's art."

What holds: on all seven harmful pads, the _fire capture shows a white-yellow flash with rays. The game frames show a fireball that is white-hot at 15 ticks, then larger, oranger and thinner at 36 ticks, and gone by the scar shot. Orange sparks fly on every harmful pad. fire_soil shows fire and sparks without thrown dirt, as the bar asks. No vanilla puff and no other mod's art is seen on a harmful pad.

Flaws a player would see (the game's own frame):

1. **A dark green streaked arc inside the antigrain fireball.** In `anti_soil_fade_screen.png`, the upper-right part of the dying fireball holds a dark olive-green arc with radial streaks and a pale blue-grey core. It spans about x 180-295 and y 85-180 of the 376 px frame, and the core is near (235,130). Crop: `D:\ClaudeWork\rimmandrake\scratch\judge7\v\anti_fade_screen_ur.png`. The arc is not fire. It looks like the air ripple drawing ground, including the blue terrain to the upper right, through the fireball. It is a shape and a tint drawn inside the burst that are not part of a fiery burst. `anti_soil_fireball_screen.png` (15 ticks) is clean. No other pad's game frame shows it. The IED ripple has died by 15 ticks.
2. **The thrown stones and dirt are hidden under the fireball.** I scaled the captures to the game frame's 15 px/cell (`D:\ClaudeWork\rimmandrake\scratch\judge7\v\stones_scale_compare.png`: captures on top, game frames below). At that scale the captures still show the stones plainly on top of the fireball: about 10 grey shards on `he_rough_fireball.png` and `he_rough_fade.png`, about 12 clods on `ied_soil_fade.png`, and about 8 clods on `he_soil_fireball.png` and `he_soil_fade.png`. The matching game frames (`he_rough_fireball_screen.png`, `he_rough_fade_screen.png`, `ied_soil_fade_screen.png`, `he_soil_fireball_screen.png`, `he_soil_fade_screen.png`) show none of them over the fireball. In the game frame, the thrown stone shows only as a few specks beyond the fireball's edge: a few brown dots above-left in `he_soil_fade_screen.png`, one speck below in `he_rough_fade_screen.png`, and the shards around `he_tile`. During both moments shown, a player sees fire and sparks, but hardly any thrown dirt or stone from the ground it hit.

What the pictures cannot show:
- No game frame was taken at the blast tick. The flash is seen only in the off-screen capture, so how the white flash looks to a player is not shown.
- No shot falls between 36 ticks and the scar. Whether the hidden stones show once the fireball has died is not shown.
- The EMP `_fire` capture is lightened evenly by about 50 levels across the frame (measured), which matches vanilla's explosion flash. The pictures cannot tell whether that vanilla flash also sits under our flash on the harmful pads.

## Other flaws seen

- Capture-only flaws. The game frames do not show these, so the player does not see them, but they make the off-screen pictures unreliable at these moments:
  - Ripple discs that show another part of the map over the burst: in `ied_soil_fireball.png`, a disc over almost the whole frame with a floor square, wall pieces and a cut muffalo; in `anti_soil_fireball.png`, a dark disc at the centre; in `anti_soil_fade.png`, a disc of smeared, stretched stripes about 14 cells across.
  - Hard stair-step squares on cell lines inside the flash and the fireball, in `anti_soil_fire.png` (frame edges) and `anti_soil_fireball.png` (left side, `D:\ClaudeWork\rimmandrake\scratch\judge7\v\anti_fb_left.png`). They follow the terrain patch edges. The game frame `anti_soil_fireball_screen.png` has none.
- emp_soil (outside this bar): the off-screen capture shows no EMP effect at all; `emp_soil_fireball.png`, `emp_soil_fade.png` and `emp_soil_scar.png` are byte-identical. The game frames show vanilla's white EMP clouds. The capture cannot see vanilla's EMP effect.
- Scars: the craters on he_soil, ied_soil and anti_soil and the scorches on he_rough, he_tile and fire_soil read as blast marks, with embers in the craters. he_water and emp_soil have no scar, as wanted. Faint reddish speckles to the right of the he_tile wall show from `he_tile_fireball.png` through `he_tile_scar.png`; they are ground matter, not the burst, and I could not identify them. `ied_soil_scar.png` has a red splat on the right edge, which looks like the muffalo's blood. On anti_soil, the crater's dust edge lies over the blue-grey terrain patches next to the soil.

## Polish

- polish: the dying fireball's outer lobes take an olive or khaki cast in both kinds of picture (he_soil, he_rough, he_water, fire_soil `_fade`). Measured hue is 33-43 degrees, a fire yellow; it reads olive only beside the red-orange.
- polish: he_tile's thrown shards read olive-green in `he_tile_fade_screen.png` (94,102,44); they are grey in the capture. Only 3 px.
- polish: he_water throws sparks but no water splash.
- polish: the antigrain crater's dark core is about 12 cells across for a 14.9-cell-radius blast, which looks small for its power (scar bar, not this one).
