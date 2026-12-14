KEEP: yes

Blind art judge, Explosive Knockback 0.3.0, in-game visit 6, scene sc_settings_sweep_show_switches.
Run: D:\RimTest\data\scratch\scene_runs\20261214T045256_scene_settings_sweep_show_switches_Steve3_2892\ (commit c2466f5180de, Steve3, session scn_5f30dedea8ae, ExplosiveKnockback DLL mvid 5bebd153, file_holds_loaded True).
Brief: design/RimMandrake/art_judge_brief.md. Contract: docstring of src/RimMandrake/ExplosiveKnockback/proof/scene_settings_sweep_show_switches.py.
I viewed all 34 pictures: 12 pad `_blast`/`_settled` shots at their full 576 px; 18 on-screen shots (136 px) at 3x nearest-neighbour (D:\ClaudeWork\scratch\judge_v6c\switches\screens_0.png and screens_1.png) and at 5x side by side (cmp_ripple4.png, cmp_ripple8.png); 4 throw shots at their full 640x576, plus crops of the colonist's cells (throw_crops.png) and of the pale blobs at the pad edges (dots.png).
Offline: T_BLAST_SHOW_OFFLINE.txt has 37 of 37 lines PASS (B_PART_FIRE_AND_FLASH, B_PART_SCREEN_SHAKE, B_PART_AIR_RIPPLE and B_PART_CRATER_SCAR built; K_S_SWITCH 2160 cases, worst 0). I re-ran T_SETTINGS_SWEEP_SHOW (`selftest_explosiveknockback_settings_sweep.py --half show`, rc 0): 21 of 21 checks PASS, including S_OFF_OWN, S_OFF_ONLY and S_LIVE for each of the 4 switches, S_ALL_OFF and S_THROW. Output: D:\ClaudeWork\scratch\judge_v6c\switches\sweep_show.txt.

## blast_show_switches_off_clean: PASS

Bar (record.json inventory, 0.3.0 text): "Each part of Explosive Knockback's blast show (fire and flash, screen shake, air ripple, crater scars) has its own on/off switch in Mod Settings, all on by default. With every switch off, Explosive Knockback draws no blast show, and the throws are the same with the show on or off."

Part by part. I checked each part present with its switch on and cleanly absent with it off:
- **Fire and flash (showFireAndFlash).**
  - On: `all_on_blast`, `off_shake_blast`, `off_ripple_blast` and `off_scar_blast`, and each of their `flash1`/`ripple4` screen shots, show our white-yellow fireball, spark streaks and dark thrown bits. In `ripple8` the fireball breaks up over the crater, with the bits flying.
  - Off: in `off_fire_flash1_screen`, `off_fire_ripple4_screen` and `off_fire_ripple8_screen` there is no fireball, spark or thrown bit of ours. Vanilla's own orange cell flecks are drawn in its place: a cross at tick 1, a 5x5 grid at tick 4, fading at tick 8. So nothing is missing or broken where our part was.
  - `off_fire_blast` and `off_fire_settled` show only the scar, with no leftover fire.
- **Air ripple (showAirRipple).**
  - On: the ring is plainly visible where no fireball covers it: a concentric ring at the centre in `off_fire_ripple4_screen`, and a clear lens disc of about 3.5 cells in `off_fire_ripple8_screen`.
  - Off: `all_off_ripple4_screen` and `all_off_ripple8_screen` show the same vanilla cell grid with no ring and no disc.
  - Not seen: on the `off_ripple` pad itself, I cannot see the ripple's absence. The fireball whites out the ring in both `all_on` and `off_ripple` at ticks 4 and 8 (cmp_ripple4.png, cmp_ripple8.png), so by eye the two pads cannot be told apart on the ripple.
  - Basis for the pass: I saw both states of the switch in the game. The off-alone independence rests on S_OFF_OWN[showAirRipple] and S_OFF_ONLY[showAirRipple] (27648 and 82944 cases, worst 0) and on K_S_SWITCH.
  - The rest stays when the ripple is off: on `off_ripple` the fireball, sparks, bits (`off_ripple_*_screen`) and scar (`off_ripple_settled`) are present, and its kick moved (row S_SHAKE off_ripple 4804 -> 5404).
- **Crater scar (showCraterScars).**
  - On: our crater appears in `all_on_settled`, `off_fire_settled`, `off_shake_settled` and `off_ripple_settled`. Rows S_SCAR show 1 crater filth of ours and 0 Filth_BlastMark on each of those pads.
  - Off: `off_scar_settled` and `all_off_settled` show only vanilla's grey Filth_BlastMark splatter, with no rim, no ejecta rays and no crater pixels of ours. Rows S_SCAR off_scar and S_SCAR all_off show 0 of ours and 1 Filth_BlastMark.
- **Screen shake (showScreenShake).**
  - No still picture can show a camera kick, so I judge this part on the program rows, not on pictures.
  - S_SHAKE: lastShakeTick lands on the pad's own blast tick when the switch is on. The blast ticks, from the `.png.json` files, are all_on 4504, off_fire 4804, off_ripple 5404 and off_scar 5704.
  - With the switch off it stays put: off_shake 4804 -> 4804 (blast at 5104) and all_off 5704 -> 5704 (blast at 6004).
  - In `RM_KnockbackShow.Draw`, lastShakeTick is written only inside the branch that calls our DoShake, so the row reads the kick itself.
- **All off.**
  - `all_off_flash1_screen`, `all_off_ripple4_screen` and `all_off_ripple8_screen` show vanilla's cell flash and grey dust only.
  - `all_off_blast` and `all_off_settled` show vanilla's Filth_BlastMark only. There is nothing of ours: no fireball, bits, ring or crater.
  - Row S_ALL_OFF: ours 0, Filth_BlastMark 1, our kick moved False.
  - Offline, S_ALL_OFF (27648 cases) shows nothing of vanilla's stopped or replayed. This is the unmodded look.
- **Throws the same, show on and show off.**
  - Row T_SAME_THROW: on and off both have to-from (1, 0), 1 cell, landed at-from (1, 0).
  - Row T_SAME_MASS: 60.75 for both.
  - Row T_LIKE_PAD: both throws are offset (2, 0) from the shell and both lie on the lane.
  - Pictures: in `throw_on_blast` and `throw_on_landed` the colonist moves from cell 22 to 23. In `throw_off_blast` and `throw_off_landed` it moves from 23 to 24: one cell east each time, on Soil.
  - The switches really were flipped between the two throws. The show-on blast laid our crater (`throw_on_blast`). The show-off blast at cell 21 laid no new crater of ours (`throw_off_landed`: only the first crater, at 20).
  - Offline, S_THROW confirms that the throw reads no show setting.

## settings_scale_and_switch: PASS (show-switch part only; the kernel-side settings are decided elsewhere)

Bar (tree.json leaf): "... and each new part switches off cleanly with the rest still working." False passes to rule out: "switching one part off breaks another"; "a part switched off falls back to the rejected hop".
- **Each switch turns off its own part only.**
  - off_fire keeps the ripple, scar and kick (`off_fire_ripple4/8_screen`, `off_fire_settled`, S_SHAKE off_fire moved True).
  - off_shake keeps the fireball, bits and scar (`off_shake_*`).
  - off_ripple keeps the fireball, scar and kick.
  - off_scar keeps the fireball, bits and kick (`off_scar_*_screen`, S_SHAKE off_scar moved True).
- **Each off state is clean.** Nothing is broken in its place, and vanilla's own piece comes back where the bar wants it: the cell flash for fire off, Filth_BlastMark for scars off.
- **The sweep puts the switches back.** The scene does this on every exit path (`finally` in `sweep`). The offline sweep's S_PARTS_SWITCHED is 4/4.
- No show part has a "hop" fallback.

## Polish
- polish: these on-screen frames (136 px for 9 cells) cannot show the ripple under the fireball at ticks 4 and 8, so the off_ripple pad cannot show its own part's absence by eye. A ripple4 shot of off_ripple with fire also off would make that pad self-evident. Blocks nothing: the ripple's on and off states are both seen (off_fire and all_off).
- polish: the off-screen `_blast` shots of off_fire and all_off are the same picture as their `_settled` shots. The off-screen capture holds no vanilla cell flecks at the blast instant. The on-screen `flash1` shots carry that evidence instead.

## Strange
- `throw_on_blast` shows our full crater but no fireball, flash or bits. Possible causes: the throw's blast is a 1-damage `explosion_at`, and `RM_KnockbackShow.BlastOf` feeds `damage = e.damAmount` against the reference damage into the plan; or the frame came before the first draw. The throw pictures are not a look check, and the throw rows are untouched. Not a finding against either bar.
- `throw_on_landed`, `throw_off_blast` and, more strongly, `throw_off_landed` show a straight-edged translucent dark band west-southwest of the colonist. It matches at equal ticks (6904) and grows by 7504, so it reads as vanilla's pawn sun shadow lengthening through the day, not a leftover of ours.
- Pale round blobs in threes at pad edges: `all_on` bottom-left, `off_ripple` bottom-right, `off_shake_settled` top-left and left (dots.png). They are already there in the `_blast` frames of all_on and off_ripple, so they come before the blast. Unidentified ground filth or stage leftovers, not a show leftover.
- The throw is 1 cell for a 2.9-radius Bomb at 2 cells with blast power from damage off. Equal on and off, so this is fine for this bar. The throw distance itself is the kernel's call, judged elsewhere.
- verdict.json: outcome SUCCESS, 16 of 16 rows, but `counts_for_bar` False. The docstring's open point: the raw settings call stamps the run EXPLORED. This judgement is of the look; whether the run counts is the Conductor's.
- S_SHAKE all_on reads t0 8296 -> t1 4504. The static outlived the stage-save load, as the script's comment says. The window test (t1 within the blast's own window) handles it correctly.
