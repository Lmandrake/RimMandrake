KEEP: yes

# Art judge: sc_settings_sweep_show_switches (Explosive Knockback 0.3.0, in-game visit 5)

- Judge: claude-opus-5-5, a fresh judge that did not make the work. First and only full look.
- Run folder: `D:\RimTest\data\scratch\scene_runs\20261213T210846_scene_settings_sweep_show_switches_Steve3_18028\` (commit a014e784a7, Steve3, mode accept, no plant; checks.json 16 of 16 rows PASS).
- Brief: `design/RimMandrake/art_judge_brief.md`. Rule: `design/RimMandrake/standing_rulings.md` §The judge refuses flaws, not polish.
- Scene description: the docstring of `src/RimMandrake/ExplosiveKnockback/proof/scene_settings_sweep_show_switches.py`.
- I looked at all 16 pictures at full size: the 12 pad shots are 576 x 576, which is 9 x 9 cells. For the four 5120 x 832 throw shots, I cropped the throw cells (x 23 to 35) at full size. The crops are under `D:\ClaudeWork\scratch\judge_v5\`.
- Two parts of the show cannot be judged from a still picture, so I judged them from program rows, and I name them below:
  - screen shake: the live S_SHAKE rows in checks.json;
  - air ripple: a distortion ring that lives about 0.19 s (`RM_KnockbackBlastRipple`, shader MoteLargeDistortionWave, growthRate 30, width 2 x radius), and the shot is taken on the blast tick. I judged it from the offline show half, which I re-ran: `python3 src/RimMandrake/ExplosiveKnockback/selftest_explosiveknockback_settings_sweep.py --half show`, rc 0, "0/21 checks failing", output at `D:\ClaudeWork\scratch\judge_v5\show_half.txt`.

## Bar blast_show_switches_off_clean: PASS

Bar (record.json inventory, id blast_show_switches_off_clean): "Each part of Explosive Knockback's blast show (fire and flash, screen shake, air ripple, crater scars) has its own on/off switch in Mod Settings, all on by default. With every switch off, Explosive Knockback draws no blast show, and the throws are the same with the show on or off."

- **Own switch, on by default.**
  - `Source/RM_KnockbackMod.cs` L146-149 sets `showFireAndFlash`, `showScreenShake`, `showAirRipple` and `showCraterScars`, each `= true`.
  - L393-404 draws four Mod Settings checkboxes: "Fire and flash", "Screen shake", "Air ripple", "Crater scars".
  - The live scene sets each switch on its own pad.
- **Every switch off: no show of ours.**
  - `all_off_blast.png`: no fireball, no white flash, no spark streaks. The ground carries only a mild radial brightening. A blast-minus-settled difference shows the same broad glow on `off_fire` as on `all_off`, so this is vanilla's own explosion flash.
  - `all_off_settled.png`: vanilla's grey Filth_BlastMark splotch. Nothing of ours.
  - checks.json, S_ALL_OFF: "ours 0 (limit 0), Filth_BlastMark 1 (want >= 1), our kick moved False (want False)".
  - Air ripple with all off: the stills cannot show it. The offline row S_ALL_OFF reads "every part as in the unmodded game ... worst 0, 27648 cases".
- **Same throws, show on or off.** I judged this from the program rows; the pictures only support it.
  - T_LIKE_PAD: both throws start at offset (2, 0).
  - T_SAME_MASS: 60.75 for both.
  - T_SAME_THROW: on to-from (1, 0), cells 1, landed (1, 0); off gives the same.
  - Offline S_THROW: "the throw reads no show setting ... 5/5 planted throw faults caught".
  - Pictures, show on: `throw_on_blast.png` shows our fireball, flash and spark streak over the colonist.
  - Pictures, show off: `throw_off_blast.png` and `throw_off_landed.png` show no fire, flash or crater of ours at the show-off shell (25, 49). The crater in those frames is the one the show-on throw left at (25, 43).

## Bar settings_scale_and_switch (the show switches part): PASS

Promise judged: each show switch turns off only its own part of the show; nothing else changes.

The pictures for each pad:

| Pad | Fire and flash (`_blast`) | Crater scar (`_settled`) | Shake (S_SHAKE) |
|---|---|---|---|
| all_on | present: white-yellow flash, spark streaks, fireball core | ours: dark crater with embers | moved |
| off_fire | absent: plain ground, the blast tick already shows our crater | ours | moved (4504 -> 4804) |
| off_shake | present | ours | not moved (4804 -> 4804) |
| off_ripple | present | ours | moved |
| off_scar | present | vanilla's Filth_BlastMark, none of ours | moved |
| all_off | absent | vanilla's mark | not moved |

The rows for each part:

- **Scars:** each S_SCAR row matches the table: 1 scar of ours and 0 vanilla marks where scars are on; 0 of ours and 1 vanilla mark where they are off.
- **Shake:** this part is judged from the program rows only (the stills cannot show it).
  - Each S_SHAKE row matches the table.
  - In the all_on row, t0 reads 6856, above the current tick: a static left over from an earlier session. The row counts a kick only inside the blast's own tick window, so this row could still fail. It is not a fault.
- **Air ripple:** this part is judged from the offline rows only (the stills cannot show it).
  - S_OFF_OWN[showAirRipple] reads worst 0: off zeroes the ring's width, life and alpha.
  - S_OFF_ONLY[showAirRipple] reads worst 0: every other part stays as at default.
  - S_LIVE[showAirRipple] reads 4752 blasts changed, so the switch is live.
  - The offline half reads `RM_KnockbackShow.Switches()` from source, so a mis-wired setting would fail it.
  - The live off_ripple pad shows that the ripple switch changes nothing else: flash, our scar and the kick are all present.

Each switch removes its own part, and the other parts stay present in the same pad. No part turned off that should stay on.

## Polish
- The air ripple is never visible in any still, because the shot lands on the blast tick and the ring is a sub-0.2 s distortion. A second `off_fire` shot about 4 to 6 ticks after the blast would let the eye confirm the ring is present, and the `all_on` vs `off_ripple` difference.
- The `throw_*_landed` shots come 600 ticks after the blast, after the colonist has wandered off. `throw_on_landed` shows it at (27, 49), and in `throw_off_landed` it has left the crop. So the shots show no landing. A shot at about 60 ticks would show the 1-cell landings side by side.
- Both comparison throws travel only 1 cell, a short throw to compare. The unlike_pad plant and offline S_THROW still show that the rows can tell two throws apart.
- The docstring (line 1 and the CONTRACT quote) still names 0.2.0 and quotes the 0.2.0 wording of the bar ("a blast looks as it does in the unmodded game"). The 0.3.0 wording is "Explosive Knockback draws no blast show". The rows test the same thing under both.
- Small pale pebbles show on several pads: `off_fire` blast and settled, `off_scar_settled`, `off_ripple_settled`, and the throw frames. They are not ours: the only filth or thing that EK's Source spawns for the show is the scar. Their source was not identified.
- `throw_off_landed.png` shows a small blood splat near (27, 51) after the 1-damage throw blast, which the docstring says "harms nobody". This is not part of the show, and the throw rows are equal.
- The hard-edged grey haze in the throw-lane frames is smoke (Ignition's since 0.3.0), not EK's.
- The run's own `verdict.json` reads `counts_for_bar: false` and `run.json` reads `identity_pending: true`. Whether this run counts for the bar is the pipeline's call, not this look's.
