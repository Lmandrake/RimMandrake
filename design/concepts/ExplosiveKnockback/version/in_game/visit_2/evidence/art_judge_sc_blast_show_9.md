KEEP: yes

# Art judge record: sc_blast_show, look 9 (fresh judge)

Run judged: `D:\RimTest\data\scratch\scene_runs\20261213T042944_scene_blast_show_Steve2_41292\` (Steve2; contract-55483a7f5099, request run_6ae29e57f3; every check in its checks.json PASS, 0 Filth_BlastMark on every pad).
Pictures read: every `_fire`, `_fireball`, `_fade` (off-screen, 64 px a cell) and `_fireball_screen`, `_fade_screen` (the game's own frame, about 15 px a cell) of all 8 pads, at full size and as one sequence per pad. `_scar` glanced at. Crops and zooms: `D:\ClaudeWork\rimmandrake\scratch\judge9\`.
Where the two kinds of picture disagree, the game frame decides (it is what a player sees).

## blast_show_fire_and_flash: PASS

Bar: "A harmful blast shows a bright fiery burst: a white flash, a fireball that swells and dies, sparks and thrown dirt or stone from the ground it hit. A flame blast shows fire without the thrown dirt. Nothing of it is the vanilla puff or another mod's art."

Per pad, in both kinds of picture unless stated:
- he_soil (Shell_HighExplosive on Soil): white flash at the blast tick; at +15 a swollen yellow-orange fireball with sparks and brown dirt clods thrown out; at +36 a thinner, darker, translucent fireball dying out. Kept.
- he_rough (on Granite_Rough): same sequence, with grey stone shards instead of dirt. Kept.
- he_tile (on TileGranite): same sequence, stone shards. Kept.
- he_water (on WaterShallow): flash, fireball swells and dies, a few embers, no dirt or stone (the plan throws none on water). The bar names "the ground it hit"; water has no dirt to throw. Kept.
- ied_soil (TrapIED_HighExplosive, radius 3.9): larger flash and fireball, dirt clods, sparks; dies at +36. Kept (game frame).
- fire_soil (Shell_Incendiary): flash, a fireball of flame tongues, no thrown dirt, dies at +36. The flame clause is kept.
- anti_soil (Shell_AntigrainWarhead, radius 14.9): a whole-frame white flash; at +15 in the game frame a huge white-yellow fireball with dark clods at its centre; at +36 more orange and translucent, the clods spread. Kept (game frame).
- emp_soil (Shell_EMP): harms nobody, outside this bar. Noted only below.
- No vanilla puff and no vanilla blast mark on any pad.

Shapes in or over the burst that are not part of a fiery burst, by kind of picture. None of them is in what a player sees of our burst, so none refuses the bar:
1. Off-screen only, ied_soil and anti_soil `_fireball` and `_fade`: a round disc of another part of the map (floor squares, striped and smeared ground, a building strip) covers the burst's centre. This is the air ripple (MoteLargeDistortionWave) being handed the main screen's image by the off-screen capture, as the scene header says. The game frame `_fireball_screen` and `_fade_screen` of both pads show a clean fireball there. Capture defect, not art.
2. Off-screen only, anti_soil `_fireball` and `_fade`, lower-left and lower edge of the burst: hard-edged pale and dark one-cell squares show through the additive fire. This is the terrain border drawn without its edge blend in the off-screen capture. In `anti_soil_fireball_screen` the same place is a soft dark strip with clean fire over it (crop `anti_ll.png`). Capture defect, not art.
3. Off-screen, he_tile `_fire`, `_fireball` and `_fade`, at px 384-448 x 256-320: a one-cell square outline shows through the fireball. It is the scene's granite watcher wall (WALL_AT, 2 cells east of the centre), seen through additive glow. In the game frame the fire covers it except a faint line on its top edge. A scene object, not burst art.
4. Game frame only, he_water `_fireball_screen` and `_fade_screen`, about 1.3 cells north of the centre at the fireball's top edge: a near-black, jagged blot about 1 cell wide, a little bigger at +36 (crop `he_water_blot.png`; a screen-against-off-screen difference confirms it is absent from every off-screen shot). Earlier runs 035220 and 041338 show the same smudge. Source, by code and not by picture: Ignition's blast smoke, vanilla Smoke flecks tinted by Ignition with a root grey of 0.08 and alpha 0.75-0.95 (`RM_BlastKernel.cs` RootGrey; `Blast.cs` ShowBlastSmoke). The off-screen capture does not draw those flecks. The blast smoke is Ignition's by ruling (bar blast_smoke_and_soot_are_ignitions; this show lays no smoke of its own), so it is not this bar's burst. What a player sees: a dark smoke puff starting to rise from the top of a water blast. What the pictures cannot show: that the blot is that puff and nothing else. The code and its screen-only presence point there.
5. emp_soil, the two kinds disagree: the off-screen `_fire` is only brighter and nothing more is drawn; the game frame shows large cream smoke clouds over the pad. The pad is outside this bar.

## Other flaws seen

- Scars (`_scar`, off-screen): none that breaks a promise. Craters on he_soil, ied_soil and anti_soil; dark scorches on he_rough, he_tile and fire_soil; none on he_water or emp_soil, matching V_SCAR_KIND.
- he_tile `_scar` shows the watcher wall as a dark box with inner perspective lines. It is the scene's wall, not a scar.

## Polish

- polish: on ied_soil `_fade` (both kinds) the dying fireball has olive or khaki patches in its upper right. They read as dull rather than fiery.
- polish: at play zoom (game frame, about 15 px a cell) the dirt clods of he_soil read as grey rounded squares, and in `he_soil_fade_screen` the faded ones read as pale squares outside the fireball.
- polish: on anti_soil the clods stay bunched near the centre of a 15-cell blast (game frame). The debris does not scale with the burst.
- polish: the scorch splat lies in the same orientation on fire_soil, he_rough and he_tile (`_scar`).
- polish: he_water shows no water splash or spray of its own. The bar does not ask for one.
