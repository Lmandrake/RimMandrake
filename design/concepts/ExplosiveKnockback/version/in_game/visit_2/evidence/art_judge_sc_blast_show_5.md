KEEP: no

# Art judge record: sc_blast_show, look 5 (fresh judge)

Judge: claude-opus-5-5, fresh. I did not make this art, and I did not read the earlier looks (1 to 4) before I judged.
Brief: `design/RimMandrake/art_judge_brief.md`.

Run judged: `D:\RimTest\data\scratch\scene_runs\20261213T032659_scene_blast_show_Steve2_36084\`
(commit dcab1894ff21, library 0.3.0, game Steve2, session scn_b10a1d2e2ac2). 16 captures at 64 px a cell: eight 9x9-cell
frames (576 px) and one 25x25-cell anti_soil pair (1600 px). contract.json does not map pads to blasts. I took each blast
kind from its pad name and from checks.json (scar kind, shake).

Crops and measurements: `D:\ClaudeWork\rimmandrake\scratch\judge5\` (pair1.png, tile_sq.png, anti_fire_800.png,
anti_corners.png, scars.png, motes.png).

## blast_show_fire_and_flash: REFUSED

Bar: "A harmful blast shows a bright fiery burst: a white flash, a fireball that swells and dies, sparks and thrown dirt
or stone from the ground it hit. A flame blast shows fire without the thrown dirt. Nothing of it is the vanilla puff or
another mod's art."

What passes: each harmful fire frame shows a white flash and our spark streaks (SparkA/B). ied_soil, he_soil and he_rough
each show one thrown clod or stone (DirtB/D, StoneD) with an ember. fire_soil shows no thrown dirt. I saw no vanilla
puff, smoke or BlastFlame, and no other mod's art, in any frame.

Flaws:

1. **No fireball is visible in any fire frame.** The promise is "a fireball that swells and dies", inside "a bright
   fiery burst".
   - In ied_soil, he_soil, he_rough, he_tile, he_water and fire_soil, the burst is a white core over a flat
     pale-yellow wash, with the four spark streaks.
   - No flame body shows: no orange or red mass, and none of the flame-edged shape of FireballA to D.
   - Measured, with a probe of the FireballA texture itself (orange 0.41, red 0.30): the orange pixel share is
     0.000 to 0.003 and the red share is 0.000 in all six frames. The white share is 0.35 to 0.64.
   - Where: the whole centre of each frame, about cells 2 to 7 of 9. The frames read as a glare or sunburst, not as
     fire.
   - Either the flash is drawn so strong that it washes the fireball out, or no fireball is drawn on the capture tick.
     If the fireball only appears on later ticks, the capture timing is a paperwork flaw: one still at flash peak
     cannot evidence "a fireball that swells and dies", so the scene owes a frame or two after the flash.
2. **anti_soil_fire.png is a blank white sheet.** 99% of the 1600x1600 frame is white (r, g > 240). Only a dirt clod
   about 1/4 cell wide sits at the centre, and a little pale-yellow wash shows in the top corners
   (anti_corners.png).
   - No fireball, no fire colour and no readable sparks.
   - Where: the whole 25x25-cell frame, out to all four edges.
   - The strongest blast shows the least fire. It is a flash with nothing fiery in it.
3. **The flame blast does not show fire distinct from the HE blast.** The promise is "A flame blast shows fire".
   - fire_soil_fire.png is the same white-and-yellow glare as he_soil_fire.png, with the same spark layout. The only
     changes are the missing clod and the ground. The mean pixel difference from he_soil is 17.6, the same as
     he_rough's 17.6.
   - Where: the whole frame. No flame, tongue or burning colour shows anywhere.

Named but not a burst flaw: in he_tile_fire.png, a pale one-cell square with a thin yellow edge sits right of the centre,
at x 385-447 and y 255-318 px. I checked it: it is the scene's one-cell wall under the flash. It is the dark charred
block in he_tile_scar.png at the same place, and checks.json V_NO_SOOT_THING names it. It is not a layer of the burst.
In ied_soil_fire.png, the pale ghost shape at the right edge (x 430-530, y 240-340) is the muffalo under the flash. It
is not a layer of the burst either.

Fix owed: I did not fix these here. The launching brief says "Do not commit anything", and my verdict must stay
independent of the work (test-2). Smallest fix, in this order:
- Cap the flash's alpha and scale, so that it peaks for a tick or two and fades fast.
- Make sure that the fireball mote (FireballA to D) is drawn at the blast tick, not washed out.
- Give the flame blast its own fire look (flame or fireball, with no white glare dominating).
- Capture one more frame per pad about 10 to 20 ticks after the blast, so that the fireball's swell is in evidence.
A new judge then looks at the repair. That is the one repair check, with no third look.

Criterion verdict: the bar is sound and attainable. The textures in the mod already hold a good fireball (FireballA to
D). It just never reads on screen.

## Other flaws seen

- emp_soil_fire.png shows bare soil: nothing at all, at tick 1801. The bar covers harmful blasts only, and EMP is
  outside it. But if an EMP blast fired here, it shows no visual of any kind, ours or vanilla's. Check that the EMP
  pad fired: checks.json has no V_SHAKE row for emp_soil. emp_soil_scar.png is also bare. That fits "scars [], want
  none".
- anti_soil_scar.png: the ground of the "soil" pad is grey (a gravel or concrete look), not soil. A brown, sharply cut
  square of other terrain shows in the top-right corner (about x 1460-1600, y 0-200 of 1600). This is a terrain fact
  of the scene, not mod art. The pad name may be wrong.
- he_water_scar.png: plain water, with no mark. That is correct (want none).
- The scars of the other pads (ied and he_soil craters; he_rough, he_tile and fire_soil scorches; the anti crater) read
  as our own art. I saw no vanilla blast mark, square or stray layer.

## Polish

- polish: the four spark streaks fall in exactly the same places in every 9x9 frame (top-left, top-right, left, bottom
  right). Several blasts seen together will look stamped. Seeding the spark angles by position would vary them.
- polish: the thrown dirt or stone is one clod at the exact centre at the capture tick. It reads as one object rather
  than a spray.
- polish: he_water throws nothing. A splash of water spray would fit "from the ground it hit", but the bar does not ask
  for it on water.
- polish: he_soil_scar.png has a pale, almost white halo fringe around the crater rim. It reads slightly as a glow
  rather than as thrown dust.
