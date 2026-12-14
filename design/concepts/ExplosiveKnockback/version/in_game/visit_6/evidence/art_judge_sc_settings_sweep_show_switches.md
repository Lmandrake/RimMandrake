KEEP: no

Blind art judge, Explosive Knockback 0.3.0, in-game visit 6, scene sc_settings_sweep_show_switches.
Run: D:\RimTest\data\scratch\scene_runs\20261214T032304_scene_settings_sweep_show_switches_Steve3_36148\ (Steve3, session scn_7694b04afe7a, commit 5887f8be14, checks 16 of 16 PASS, verdict SUCCESS, counts_for_bar false).
Brief: design/RimMandrake/art_judge_brief.md. Contract: test_table.json "sc_settings_sweep_show_switches" (observes: "sc_settings_sweep with each show switch off in turn, and a throw compared show-on against show-off") and the docstring and JUDGE line of src/RimMandrake/ExplosiveKnockback/proof/scene_settings_sweep_show_switches.py.
I viewed all 16 pictures at full resolution: the six pads as blast|settled pairs (576 px each), and the throw lane as full-resolution crops plus one overview. My crops, pairs and difference images are in D:\ClaudeWork\scratch\judge_v6\switches\.

**The one flaw, shared by both bars:**

The `<pad>_blast` pictures are taken about 0.42 to 0.55 s after the blast. I measured this from the picture itself. In all_on_blast, a spark streak (RM_KnockbackBlastSpark: speed 5 to 12 cells/s, life 0.25 + 0.3 s) lies about 5 cells from the centre. Debris lies in a ring at about 3.5 cells (RM_KnockbackBlastDirt: 2 to 7 cells/s). By that time, these parts are already gone:
- our air ripple (RM_KnockbackBlastRipple: life = rippleSeconds = 2 x er / 30, about 0.19 s for this shell; growing at 30 cells/s, it would already be wider than the 9-cell frame);
- our flash (0.06 + 0.14 s);
- vanilla's ExplosionFlash (0.05 + 0.1 s);
- vanilla's BlastDry cell flecks (0.2 s).

The white glow in the fire-on frames is our fireball (0.03 + 0.22 + 0.6 s), not the flash.

So no picture can show the air ripple, on or off, and no row reads it. The docstring says: "fire, flash and ripple are flecks, which no reader reaches". The scene promises that the judge reads in the pictures "off_ripple shows no ripple ring" and "all_on shows every part". The second promise also covers the ripple, and it cannot be checked. If the ripple switch were ignored, or if the ripple were never drawn, this scene would still pass. That is a promise nobody would notice broken, and a wrong test.

Pixel check: all_on_blast against off_ripple_blast differs by a mean of 4.5/255, and the difference has no ring structure. The off-centre noise is the soil texture, which is offset between pads 36 cells apart. The same noise is in off_scar (24 cells apart) and absent in off_shake (48 cells apart). See D:\ClaudeWork\scratch\judge_v6\switches\diff_vs_allon_shake_ripple_scar.png.

The same timing hides the "in its place" half for the fire switch. The JUDGE line promises "all_off shows vanilla's own flash". RM_KnockbackShowPlan.Plan does give vanilla its visuals back when showFireAndFlash is off (suppressVanillaVisuals is set only under fireAndFlash). But in off_fire_blast and all_off_blast, no flash of either kind is visible, because both have died before the shot. The frames show nothing broken. They also cannot show that vanilla's flash is back.

Smallest fix (attainable, one live rerun). Either one closes the gap:
- Take each `<pad>_blast` shot inside about 0.1 s of the blast. Flecks age only while the game runs, so pause on the blast tick and shoot before any frame advances.
- Or add a static `lastRippleTick` and `lastFlashTick` beside the existing `RM_KnockbackShow.lastShakeTick`, with S_RIPPLE and S_FIRE rows read like S_SHAKE (moved iff the switch is on), and a plant `switches_ignored` that turns them red.

Test-2 reason for not fixing it myself: this brief makes the clone read-only for me except this file, and the fix needs a live rerun on a game seat.

## settings_scale_and_switch: REFUSED

Bar (tree.json, experience): "... each new part switches off cleanly with the rest still working."

What I could see:
- **Fire and flash.** Present in all_on, off_shake, off_ripple and off_scar at blast. Absent in off_fire_blast and all_off_blast: no fireball, sparks, debris or flash of ours.
- **Crater scars.** Ours in the settled frames of all_on, off_fire, off_shake and off_ripple. Absent in off_scar_settled and all_off_settled, where only vanilla's Filth_BlastMark (the 7-cell grey blotch) remains. The S_SCAR rows agree: 1/0 of ours and 0/1 vanilla.
- **Screen shake.** A capture of a fixed map rect cannot show shake: off_shake_blast is pixel-identical to all_on_blast (mean difference 0.52). The S_SHAKE rows carry this part: moved inside the blast window iff on, in all six pads.
- **The rest still working.** In each one-off pad, the other visible parts are present.

Refused on the ripple: whether the air-ripple switch "switches off cleanly", and whether its part is there when on, is not observable in any picture or row. See "The one flaw" at the top of this file.

Pictures: all_on_blast.png, off_ripple_blast.png, all_on_settled.png, off_fire_blast.png, off_fire_settled.png, off_shake_blast.png, off_scar_blast.png, off_scar_settled.png, all_off_blast.png, all_off_settled.png.

## blast_show_switches_off_clean: REFUSED

Bar (record.json "what"): "Each part of Explosive Knockback's blast show (fire and flash, screen shake, air ripple, crater scars) has its own on/off switch in Mod Settings, all on by default. With every switch off, Explosive Knockback draws no blast show, and the throws are the same with the show on or off."

What I could see:
- **With every switch off.** all_off_blast and all_off_settled show nothing of ours: no fire, no flash, no crater. Only vanilla's blast mark and a soft grey haze remain (Ignition's smoke; see Strange). S_ALL_OFF agrees: ours 0, Filth_BlastMark 1, no kick.
- **The throws.** T_SAME_MASS: 60.75 both. T_SAME_THROW: launch (1, 0), 1 cell, landed (1, 0) both. T_LIKE_PAD: offset (2, 0) both. The pictures cannot show the throws (see Strange), so this half rests on the journal rows. The code supports it: the show hook is a separate Prefix/Postfix on Explosion.StartExplosion that touches only doVisualEffects, screenShakeFactor and the pre-spawn mark. This half passes.

Refused on the air ripple: "air ripple ... has its own on/off switch" cannot be told from these pictures, on or off. See "The one flaw" at the top of this file.

Pictures: the same as for settings_scale_and_switch, plus throw_on_blast.png, throw_on_landed.png, throw_off_blast.png and throw_off_landed.png.

## Polish

- polish: the docstring's T_LIKE_PAD line says "the lane is staged Soil". The colonist walks between pads, so the on throw happened at (18,54), outside the staged lane (z 40 to 52), and outside the picture rect.

## Strange

- **Ignition smoke seam.** In throw_off_blast and throw_off_landed there is a square-edged grey patch around the off shell (14,50). Its hard edges fall exactly on map-section boundaries: x = 17 at px 192 from the frame's left edge, and z = 51 at px 128 from the top. It is Ignition's section-painted smoke (src/RimMandrake/Ignition/Source/Kernel/RM_SmokePaint.cs, "each cloud quad is clipped to the section that draws it"). The neighbouring sections did not draw their share, so the smoke stops on a hard section seam. This is not Explosive Knockback's show; smoke is Ignition's since 0.3.0. A normal blast near a section edge reaches it, so it passes test 1. It is NOT filed, because this brief gave me no repo write. The launcher owes a rimflow item for Ignition.
  Evidence: D:\ClaudeWork\scratch\judge_v6\switches\throw_off_leftcrop.png
- **The throw pictures cannot show the throw.** throw_on_blast has no colonist in the frame (the colonist is at z 54). Both `_landed` shots come 600 ticks after the blast, after the colonist has walked off. The colonist was at about (16,50) in on_landed and about (22,48) in off_landed, against journal landings of (19,54) and (17,50).
- **A 1-cell throw is a coarse comparison.** A small show-dependent change in force would round away. A longer throw (more force, or a closer blast) would make T_SAME_THROW sharper.
- **Repeated randomness.** The four fire-on blast frames (all_on, off_shake, off_ripple, off_scar) repeat the same spark and debris layout almost pixel for pixel, although they blasted at different ticks.
- **Blood after a harmless blast.** In throw_off_landed there is a red blood speck beside the colonist's path, after a 1-damage blast that "harms nobody". It is probably landing impact damage. It is not this bar's question.
- **The run counts for no bar.** verdict.json has counts_for_bar false and stamps SAVE_DIRTY and TUNED.
