KEEP: yes

# Art judge record: sc_blast_show (Explosive Knockback 0.3.0, in-game visit 4)

Judge: a fresh blind art judge that did not make the work. Brief: `design/RimMandrake/art_judge_brief.md` and "a judge refuses flaws, not polish".
Date: 2026-12-13.

Run folder judged: `D:\RimTest\data\scratch\scene_runs\20261213T110434_scene_blast_show_Steve2_41592\`

Pictures read. Each was viewed at full size. The game frames were also viewed at x3/x4 nearest-neighbour; crops and zooms are under `D:\ClaudeWork\rimmandrake\scratch\judge_visit4\`.
- Pads: ied_soil, he_soil, he_rough, he_tile, he_water, fire_soil, emp_soil and anti_soil.
- For each pad: `<pad>_fire.png` (blast tick), `<pad>_fireball.png` (+15 ticks), `<pad>_fade.png` (+36), `<pad>_scar.png` (+336), and the game's own frames `<pad>_fireball_screen.png` and `<pad>_fade_screen.png`.
- `checks.json` was also read: 28 of 28 rows PASS.

Rule applied: where an off-screen capture and a `_screen` game frame disagree, the game frame decides.

## blast_show_fire_and_flash: PASS
Bar: "A harmful blast shows a bright fiery burst: a white flash, a fireball that swells and dies, sparks and thrown dirt or stone from the ground it hit. A flame blast shows fire without the thrown dirt. Nothing of it is the vanilla puff or another mod's art."

**The flash.** Every harmful pad has a white flash with rays at the blast tick:
- it fills the 9-cell frame for the HE and IED pads;
- it fills the whole 25-cell frame for the antigrain.

**The fireball.**
- At +15 there is an orange-yellow fireball, about 4.7 cells across for HE.
- At +36 it is bigger and duller, so it reads as dying.
- The game frames match.

**What each ground throws.**
- On soil, brown dirt clods are thrown.
- On rough granite and granite tile, grey stone shards are thrown.
- Spark streaks show on every harmful pad.

**The flame blast (fire_soil).** It shows flash and fire with sparks and no thrown dirt.

Nothing seen is the vanilla grey puff or another mod's art.

COULD NOT LOOK: whether the fireball swells and dies smoothly. That is motion, and the stills show only +15 and +36.

## blast_show_air_ripple: COULD NOT LOOK
Bar: "A ring of bent air runs out from a blast to about its edge and is gone in a moment; the ground seen through it wobbles. A small blast shows a small faint ring and a big blast a wide strong one."

The ripple bends the on-screen image and moves, and a still cannot show a wobble. The HE ripple lives about 12 ticks, so it is gone before the first shot at +15.

None of the game frames shows a ring that a player could point at:
- on ied_soil and anti_soil the fireball covers the ring's radius at +15 and +36;
- the HE ripple has died before +15.

The off-screen capture draws the ripple area as a hard disc of stale map content. This is an instrument artifact, and the game frames overrule it. Its extent does say something:
- on ied_soil the disc is about the blast size at +15;
- on anti_soil it is about 3.7 cells at +15 and about 9 cells at +36.

So the ripple exists, grows outward, and is larger for the bigger blast. Whether it is faint or strong, and whether the ground wobbles, needs a human watching in game or a video.

## blast_show_crater_scar: PASS for what a still shows; COULD NOT LOOK for days later, rain, time and cleaning
Bar: "A blast on open ground leaves an ugly scar: torn, burnt ground with a dark ragged rim, bigger for a bigger blast. The scar is still there days later. Rain and time wear it away, and a colonist can clean it."

**Craters on soil (`_scar`, +336 ticks).**
- he_soil, ied_soil and anti_soil each show a dark brown torn crater with a ragged dark rim and ash streaks.
- The size rises with the blast: Crater 7, then 10, then 20 (checks: V_SCAR_SIZE [7, 10, 20], strictly rising). In the pictures the antigrain crater is about 16 cells across.

**Scorches on other ground.** he_rough, he_tile and fire_soil leave a black scorch splat, burnt with a ragged rim.

**No scar where none belongs.** he_water and emp_soil leave no scar, and Filth_BlastMark is 0 on every pad.

**What these pictures cannot show.**
- Every scar here is judged from the off-screen capture only, since the run took no `_scar` game frame.
- COULD NOT LOOK: still there days later; rain and time wearing it away; a colonist cleaning it. None of these is in this run.

## blast_show_scales_with_damage: PASS for flash, fireball, scar and shake; COULD NOT LOOK for ripple
Bar: "A small blast and a big blast side by side: the big one is plainly the bigger show in every part that Explosive Knockback draws: flash, fireball, shake, ripple and scar."

| Part | HE (r2.9) | IED (r3.9) | Antigrain | Source |
|---|---|---|---|---|
| Flash | fills a 9-cell frame | fills a 9-cell frame | fills a 25-cell frame | pictures |
| Fireball | about 4.7 cells at +15 | larger | 25+ cells | pictures |
| Scar | 7 wide | 10 wide | 20 wide | pictures and checks |
| Shake kick | 0.1526 | 0.2053 | 0.7842 | checks; V_SHAKE_SIZE |

The ripple is COULD NOT LOOK, as in the air_ripple section. The only hint is the off-screen disc, which is larger for the antigrain.

## blast_show_screen_shake: COULD NOT LOOK in pictures; judged from checks.json readings only
Bar: "The screen shakes when a blast goes off in view, harder for a bigger blast and for a nearer one, and a far small blast does not shake it at all. One slider in Mod Settings sets how hard, down to none."

This is judged from `checks.json` readings only. A still cannot show a shake.

What the readings support:
- **harder for a bigger blast:** HE and fire 0.1526, IED 0.2053, antigrain 0.7842;
- **no shake from the harmless EMP:** shook False, kick None.

There is no reading in this run for:
- "harder ... for a nearer one";
- "a far small blast does not shake it at all";
- "One slider in Mod Settings sets how hard, down to none". This run did not test it; the settings sweep tests only the on/off switch.

## blast_smoke_and_soot_are_ignitions: PASS for the Ignition-loaded half; COULD NOT LOOK for the Ignition-absent half
Bar: "With Ignition loaded, a blast shows one smoke and one soot. With Ignition absent, the blast still flashes, shakes, scars and throws, and leaves no smoke and no soot."

**Smoke.** In the `_fireball` and `_fade` frames, off-screen and in game, each blast shows one family of grey smoke wisps, not doubled.

**Soot.**
- The granite wall by he_tile wears Ignition's soot, RM_IgnitionSoot_Charred (checks V_NO_SOOT_THING). It is not a soot of Explosive Knockback's.
- The muffalo on ied_soil carries no RM_KnockbackSoot (V_NO_SOOT_PAWN).

COULD NOT LOOK: the Ignition-absent half, because Ignition is loaded in this run.

## every_harmful_blast_throws (the look part only): PASS
- Each harmful pad (he_soil, he_rough, he_tile, he_water, ied_soil, fire_soil and anti_soil) shows its show: flash, fireball, sparks, and thrown dirt or stone where the ground has some.
- emp_soil shows no fiery show and no scar, in the off-screen frames and in the game frames.

## Polish (one line each; no ticket, blocks nothing)
- polish: the scorch on rough granite and granite tile (he_rough, he_tile) reads as burnt but not torn. Stone does not tear, so this is arguably right.
- polish: he_water throws no water splash or spray. It gets flash and fireball over water, and no scar, which is correct.
- polish: the flame blast's fireball sits about 0.6 cells off the pad centre.
- polish: the IED crater's bowl sits somewhat right of the scar's centre.

## Strange things no bar covers
**Off-screen ripple artifact.** On ied_soil `_fireball` and anti_soil `_fireball`/`_fade`, the off-screen capture shows a hard disc over the burst: stale map content from other pads, or half smeared ground and half black split by a vertical line. The game frames show no such disc. This is the known artifact of capturing a screen-bending mote off-screen, which `scene_blast_show.py` documents. It is not what a player sees.

**Gas clouds on the EMP pad.** emp_soil `_fireball_screen` and `_fade_screen` show pale white smooth gas clouds over the upper-left half, whiter at +36. The off-screen frames do not show them. They are most likely smoke gas drifting from the fire_soil fires 18 cells to the left, not Explosive Knockback's. No reading separates them.

**Uniform brightening on the EMP `_fire` frame.** The off-screen emp_soil `_fire` frame is brightened flat and uniformly, by about +50 RGB at corner and centre alike. It is not fiery and has no shape. It may be vanilla's EMP flash or a capture-exposure effect; a player at normal zoom would not read it as a fiery show.

**No game frame for blast tick or scar.** The run has no `_screen` frame for the blast tick or for the scar. So the flash and the scar are judged off-screen only. Nothing disagreed where both existed.
