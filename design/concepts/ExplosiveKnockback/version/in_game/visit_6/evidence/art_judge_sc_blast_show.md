KEEP: no

Blind art judge, sc_blast_show, run D:\RimTest\data\scratch\scene_runs\20261214T032001_scene_blast_show_Steve3_39204\ (commit 5887f8be1487, Steve3, mode accept). I viewed all pictures at full size. checks.json reads 28 of 28 PASS; verdict.json reads SUCCESS with counts_for_bar false.
The receipt's dll list shows RimMandrakeIgnition loaded, so this is the joint list with Ignition. The scene docstring says "this scene loads EK alone", and that is not true for this run.
The art that the run does show is sound: fire, flash, thrown ground, scars, and growth with size. Each refusal below is a promise of the bar that this run does not show at all. None is an ugly or wrong picture.

## every_harmful_blast_throws: REFUSED
Bar: "Grenades, mortars and other bombs throw at full strength, fire and incendiary blasts at about half, and another mod's damaging explosion throws too (...), while the player sees EMP, smoke and other harmless bursts throw nothing."
Flaw: the scene stages no colonist beside any blast. It compares no throw lengths and reads no journal strengths. It has no smoke, stun, extinguish, toxic gas or other-mod blast. The only thing that could be thrown is the muffalo by ied_soil. It sits in a different place between ied_soil_fire.png and ied_soil_scar.png, but nothing measures that move, and nothing compares it with another blast type. emp_soil_*.png show no throw, but the pad had nothing on it to throw. Not shown: the scene cannot pass this bar.

## blast_show_fire_and_flash: PASS
Pictures: he_soil_fire.png, he_soil_fireball_screen.png, he_soil_fade_screen.png, he_soil_fireball.png, he_soil_fade.png; ied_soil_fire.png, ied_soil_fireball_screen.png, ied_soil_fade_screen.png; he_rough_fire.png, he_rough_fireball(_screen).png; he_tile_fire.png, he_tile_fireball(_screen).png; he_water_fireball(_screen).png; fire_soil_fire.png, fire_soil_fireball(_screen).png, fire_soil_fade(_screen).png; anti_soil_fire.png, anti_soil_fireball_screen.png, anti_soil_fade_screen.png; emp_soil_*.png.
- Each harmful blast shows a white flash at t0 with spark streaks (he_soil_fire), then an orange fireball at +15 that swells larger and thinner by +36 and dies.
- The thrown material follows the ground: soil throws dark clods (he_soil, ied_soil, anti_soil); rough granite and tile throw grey angular stone shards (he_rough, he_tile); water throws nothing.
- The incendiary shell on soil (fire_soil) shows fire with no thrown dirt, as the flame clause asks.
- None of it is the vanilla puff or another mod's art. EMP shows only vanilla BlastEMP clouds in emp_soil_*_screen.png, as a harmless burst should. The V_NO_VANILLA rows agree.
- ied_soil_fireball.png, anti_soil_fireball.png and anti_soil_fade.png (off-screen captures) are spoiled by the capture artifact the docstring describes: a dark disc of another map area inside the ripple. I judged those moments from the _screen captures, which are clean.

## blast_show_screen_shake: REFUSED
Judged from the program rows; a still cannot show motion. Rows: kick ied 0.2053, he pads 0.1526, anti 0.784; EMP did not shake; V_SHAKE_SIZE 0.1526 < 0.784.
Bar: "The screen shakes when a blast goes off in view, harder for a bigger blast and for a nearer one, and a far small blast does not shake it at all. One slider in Mod Settings sets how hard, down to none."
Flaw: the rows show only "harder for a bigger blast", and only with the camera centred on each pad. The run reads no shake at two distances ("harder ... for a nearer one", "a far small blast does not shake it at all"). It never sets the slider to none ("down to none"). The contract's observes line asks for both ("camera shake after a small and a big blast at the same distance and with the slider at none"). Those promises are not shown.

## blast_show_air_ripple: REFUSED
Judged from program rows and stills. The program has no ripple row at all.
Bar: "A ring of bent air runs out from a blast to about its edge and is gone in a moment; the ground seen through it wobbles. A small blast shows a small faint ring and a big blast a wide strong one."
Flaw: no picture shows the ring. The only trace is the off-screen artifact discs in ied_soil_fireball.png (about 3.6 cells), anti_soil_fireball.png (about 3.75 cells) and anti_soil_fade.png (about 9 cells). Those discs show that a distortion fleck is live, but not how it looks. The _screen captures at +15 and +36 show no ring for any pad. The contract asks for "the air ring over a tiled floor", and the proof note for a frame sequence. he_tile_*.png carry no such sequence, and no row reads the ring's size or strength.

## blast_show_crater_scar: REFUSED
Pictures: he_soil_scar.png, ied_soil_scar.png, anti_soil_scar.png, he_rough_scar.png, he_tile_scar.png, fire_soil_scar.png, he_water_scar.png, emp_soil_scar.png.
- The look passes. Soil gets torn, cracked, burnt craters with a dark ragged rim and a dust spray, growing with the blast: Crater 7, ied 10, anti 20, so V_SCAR_SIZE is 7 < 10 < 20. Stone and tile get a black ragged scorch (Scorch 7, 5). Water and EMP get no scar.
Bar: "The scar is still there days later. Rain and time wear it away, and a colonist can clean it."
Flaw: every scar picture is taken about 336 ticks after the blast. The run never shows the scar a day later, after rain, or after a colonist cleans it, though the contract's observes line asks for "the scar after the blast, after a day and after cleaning". Persistence, wearing and cleaning are not shown.

## blast_show_scales_with_damage: REFUSED
Pictures: he_soil_fireball_screen.png against anti_soil_fireball_screen.png; he_soil_fade_screen.png against anti_soil_fade_screen.png; he_soil_fire.png against anti_soil_fire.png; he_soil_scar.png against anti_soil_scar.png. Rows: kick 0.1526 against 0.784.
- Four parts scale plainly. The antigrain flash whites out the frame, and its fireball is several times the HE fireball. Its scar is Crater 20 against 7, and its kick is about 5 times larger.
Bar: "the big one is plainly the bigger show in every part that Explosive Knockback draws: flash, fireball, shake, ripple and scar."
Flaw: the ripple is not shown for either blast (see blast_show_air_ripple), so "every part ... ripple" is not shown.

## blast_smoke_and_soot_are_ignitions: REFUSED
Evidence: the receipt lists RimMandrakeIgnition as loaded. On soot, V_NO_SOOT_THING reads "the wall by he_tile wears RM_IgnitionSoot_Charred", V_NO_SOOT_PAWN reads RM_KnockbackSoot False, and the muffalo in ied_soil_scar.png is darkened (Ignition's pawn soot). So the run shows Ignition's soot and no soot of EK's own.
Bar: "With Ignition loaded, a blast shows one smoke and one soot. With Ignition absent, the blast still flashes, shakes, scars and throws, and leaves no smoke and no soot."
Flaw:
- (1) No smoke is visible in any picture. Ignition's Blast.cs ShowBlastSmoke draws dark vanilla Smoke flecks that last 6 s or more when the camera is on the blast. But the off-screen captures do not draw vanilla cell flecks (the EMP clouds appear only in the _screen captures). The _screen captures stop at +36 ticks, under the fireball, and no smoke shows in them. So "one smoke" is not shown, and its absence is not shown either.
- (2) The run never stages the Ignition-absent half: it has no run on EK's own list and no zero-smoke, zero-soot read. Stage 3 of the test_table changed_in_0_3_0 asks for both lists.

## Polish
- The soil clods are uniform round dark squares-to-blobs. They read as clods, but mixing sizes would read better (he_soil_fireball_screen.png, anti_soil_fade_screen.png).
- he_water shows no splash or spray in place of thrown ground (he_water_fireball_screen.png). It shows fire only, which the bar allows.
- The 20-wide antigrain crater is rather regular and ring-like next to the ragged smaller craters (anti_soil_scar.png).
- The antigrain clods stay clustered near the centre at +36 and do not fly out to the fireball's edge (anti_soil_fade_screen.png).

## Strange
- The off-screen ripple-disc artifact spoils ied_soil_fireball.png, anti_soil_fireball.png and anti_soil_fade.png. Each shows a dark disc of another map area (tiles and blocks). The docstring knows of it, but those three pictures are useless as evidence.
- he_tile_fireball_screen.png and he_tile_fade_screen.png show a long dark diagonal band at the lower left, probably the wall's shadow at a low sun. In the off-screen he_tile frames, a slightly lighter rectangle shows at the right.
- The muffalo by ied_soil is tinted dark blue-grey to black with a heavy outline and red blood, and it changes position between frames. If that is Ignition soot, it is heavy for one blast.
- The docstring says "this scene loads EK alone", yet the receipt shows Ignition loaded.
- V_NO_SOOT_THING passes on Ignition's RM_IgnitionSoot_Charred: the row only refuses RM_FE_Charred.
- verdict.json carries counts_for_bar false with the SAVE_DIRTY and TUNED stamps, so this run cannot count for any bar whatever this judge says.
