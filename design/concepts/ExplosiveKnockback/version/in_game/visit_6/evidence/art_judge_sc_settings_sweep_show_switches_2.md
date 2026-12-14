KEEP: no

Judge: fresh blind art judge (second judgement of this scene, visit 6). I did not read any earlier judgement.
Run: D:\RimTest\data\scratch\scene_runs\20261214T043130_scene_settings_sweep_show_switches_Steve3_18992\ (commit 385036dbd40c, game Steve3, mode accept; checks.json 16/16 PASS; verdict SUCCESS).
Offline lines: T_BLAST_SHOW_OFFLINE.txt (37/37 PASS, incl. K_S_SWITCH and B_PART_*); T_SETTINGS_SWEEP_SHOW run again by me (`selftest_explosiveknockback_settings_sweep.py --half show`, rc 0, 21/21 PASS, 2/2 planted map faults and 5/5 planted throw faults caught; output D:\ClaudeWork\scratch\judge_v6b\switches\T_SETTINGS_SWEEP_SHOW.txt).
Every picture was viewed at full size or by full-resolution crop; contact sheets and crops are in D:\ClaudeWork\scratch\judge_v6b\switches\.

## settings_scale_and_switch: PASS

Judged here: only its show-switch part ("each new part switches off cleanly with the rest still working"). The kernel-side settings are decided elsewhere.

Each part, seen on and off, on the six Shell_HighExplosive pads (radius 2.9, Soil 9x9):

- Fire and flash. On: `all_on_blast`, `off_shake_blast`, `off_ripple_blast`, `off_scar_blast` and their `_flash1_screen` / `_ripple4_screen` show our big flash, fireball, sparks and streaks, and dark thrown bits. Off: `off_fire_blast`, `off_fire_flash1_screen`, `all_off_blast`, `all_off_flash1_screen` show none of these. In their place is vanilla's own blast: the BlastDry cell squares, a faint vanilla flash (corner brightness flash1 to ripple8: off_fire 74 to 66, all_off 80 to 72), and vanilla smoke puffs in `all_off_ripple4/8_screen`. Nothing is left over and nothing is broken.
- Air ripple. On: `off_fire_ripple4_screen` shows a clear concentric ring at the centre that bends the cell squares, and `off_fire_ripple8_screen` shows the larger disc. Off: `all_off_ripple4_screen` and `all_off_ripple8_screen` show no ring. `off_ripple_ripple4/8_screen` show the fire and flash whole, with a sharper fireball edge than `all_on_ripple8_screen`, which smears at its top-right edge (the ripple). No hole and no leftover.
- Screen shake. A still picture cannot show it. It is decided by row S_SHAKE: the camera moved on all_on, off_fire, off_ripple and off_scar, and did not move on off_shake or all_off. The offline rows S_OFF_OWN, S_OFF_ONLY and S_LIVE for screenShake back this up. For a camera kick this is the right instrument, and I accept it.
- Crater scars. On: `all_on_settled`, `off_fire_settled`, `off_shake_settled` and `off_ripple_settled` show our crater. Row S_SCAR gives 1 RM crater and 0 Filth_BlastMark for each. Off: `off_scar_settled` and `all_off_settled` show vanilla's grey Filth_BlastMark speckle and no crater of ours. S_SCAR gives 0 ours and 1 BlastMark. Vanilla's mark comes back whole.
- "The rest still working": on each single-off pad the other three parts are present (pictures above; S_SHAKE and S_SCAR rows per pad).
- Offline: B_PART_FIRE_AND_FLASH, B_PART_SCREEN_SHAKE, B_PART_AIR_RIPPLE and B_PART_CRATER_SCAR (each built with switch, defs, own art and code); K_S_SWITCH "each part off shows none of that part and leaves the rest; all off leaves the vanilla blast whole | worst 0 | cases 2160"; T_SETTINGS_SWEEP_SHOW S_PARTS_SWITCHED 4/4, with S_OFF_OWN, S_OFF_ONLY and S_LIVE for all four switches.

## blast_show_switches_off_clean: REFUSED

Bar: "Each part of Explosive Knockback's blast show (fire and flash, screen shake, air ripple, crater scars) has its own on/off switch in Mod Settings, all on by default. With every switch off, Explosive Knockback draws no blast show, and the throws are the same with the show on or off."

The first two clauses are kept and seen. Each part has its own switch, as in the section above. With every switch off, the `all_off_*` pictures show only vanilla's blast: the cell squares, a faint flash, smoke and Filth_BlastMark. Nothing of ours is shown. Row S_ALL_OFF and offline S_ALL_OFF/K_S_SWITCH agree.

Flaw: the clause "the throws are the same with the show on or off" cannot be seen in this run, and the in-game row that stands behind it is a wrong test.

1. The four throw pictures do not show a throw. `throw_on_blast.png`, `throw_on_landed.png`, `throw_off_blast.png` and `throw_off_landed.png` show an empty Soil lane, with no colonist and no blast. Only a little vanilla smoke drifts in at the left edge. `throw_on_landed.png` and `throw_off_blast.png` are byte-identical (md5 a073d9d0..., both tick 6904). A part that cannot be seen is not a pass.
2. The throws did not happen on the staged like pad. Receipt 2 stages "terrain lane: Soil over 80x13 at 14,40" (x 14 to 93, z 40 to 52) and the colonist at map (22,46). The colonist was not held or put back during the roughly 1800-tick pad sweep, so it wandered. The code sets the shell 2 cells west of wherever the colonist stands at throw time. Row T_LIKE_PAD records "on: colonist (12, 39), shell (10, 39); off: colonist (8, 45), shell (6, 45)". Both places are off the staged lane. (8,45) and (6,45) are even outside the station's x 10 start, on ground nobody staged. T_LIKE_PAD's own contract says "the lane is staged Soil; no terrain path is reviewed", yet it PASSed because it checks only the 2-cell offset. So it is a wrong test: it certifies a like pad it never read.
3. The throws compared are only 1 cell each (T_SAME_THROW: to-from (1,0), cells 1, landed (1,0) for both). The contract talks of a throw at full force. A 1-cell throw on two different, unstaged pads is a weak in-game comparison, even though T_SAME_MASS (60.75 both) and T_SAME_THROW agree.

What does stand: offline T_SETTINGS_SWEEP_SHOW S_THROW ("the throw reads no show setting, carries no show field, reads none of the show's writes", 10 cases, 5/5 planted throw faults caught) and B_VISUAL_ONLY. This is good static evidence that the show cannot change the throw. But the scene was put forward as the in-game witness, and its throw half shows nothing and passes a false row. The in-game half of the clause is not met.

Smallest fix (owed by the parent; I may write only this file and must not commit, so I cannot make it):
(a) Before each throw, put the colonist back at COLONIST (22,46) and hold it there (draft it, or teleport it just before `s.act.explode`), so both throws run on the staged Soil lane.
(b) Make T_LIKE_PAD read the terrain under the colonist and the shell and check lane membership (rect 14,40,80,13), and fail when either is off the lane. Write the test first: plant an off-lane position and see the row fail.
(c) Frame `throw_*` shots on the colonist so the throw and the landing are visible.
(d) Rerun the scene and have a new judge look at it.

## Polish

- `all_on_settled` crater art (deep, rimmed) differs from the three identical craters on off_fire, off_shake and off_ripple (pale dust fringe). This is most likely a random variant. It is not a switch fault.
- The ripple is hidden under our flash at ripple4 on all_on and off_ripple. A ripple-only pad (fire off) shows it best, and off_fire already does that.
- Pale pebble blobs lie on some pads (already present at the blast tick, for example `all_off_blast` near (443,108) and (210,395), the lower right of `off_scar`, and the lower left of `off_ripple`). These are ground stones, not ours, but they add clutter when looking for leftovers.

## Strange

- `throw_on_landed.png` and `throw_off_blast.png` are byte-identical: two shots that should be at different times are the same frame (tick 6904).
- `RM_KnockbackShow.lastShakeTick` reads 8296 at the start, carried from an earlier run in the same game. S_SHAKE compares movement per pad, so the row is unaffected. It is still a stale value that a reader can trip on.
- The docstring says "one colonist thrown twice on a like pad … at full force", but the throws were 1 cell each, at different places.
- The receipts for the two throw explosions (130, 141) print only "explode : done", with no cell, so the place of the blast can only be worked out from T_LIKE_PAD.
