KEEP: yes

# Art judge record: sc_settings_sweep_show_switches (Explosive Knockback 0.3.0, in-game visit 4)

Judge: a fresh blind art judge that did not make the work. Brief: `design/RimMandrake/art_judge_brief.md` and "a judge refuses flaws, not polish".
Date: 2026-12-13.

Run folder judged: `D:\RimTest\data\scratch\scene_runs\20261213T110705_scene_settings_sweep_show_switches_Steve2_36580\`

Pictures read:
- **Switch states.** The states are all_on, off_fire, off_shake, off_ripple, off_scar and all_off. Each has `<state>_blast.png` and `<state>_settled.png` (576 px, 9 cells). All twelve were viewed at full size, set side by side in grids under `D:\ClaudeWork\rimmandrake\scratch\judge_visit4\r2_grid_*.png`.
- **Throw shots.** `throw_on_blast.png`, `throw_on_landed.png`, `throw_off_blast.png` and `throw_off_landed.png` (5120 x 832, 80 x 13 cells). I scanned them cell by cell and viewed crops at full size.
- **Readings.** `checks.json`: 16 rows, all PASS.

This run has no `_screen` game frames, so every picture is an off-screen capture.

## blast_show_switches_off_clean: PASS (fire and scar by pictures; shake by readings; ripple and "on by default" COULD NOT LOOK; throws by readings only)
Bar: "Each part of Explosive Knockback's blast show (fire and flash, screen shake, air ripple, crater scars) has its own on/off switch in Mod Settings, all on by default. With every switch off, Explosive Knockback draws no blast show, and the throws are the same with the show on or off."

| State | Flash at the blast | Settled ground | Shake (checks) |
|---|---|---|---|
| all_on | white flash with rays | our torn crater | moved |
| off_fire | none: plain ground | our crater remains | moved |
| off_shake | present | our crater | did not move |
| off_ripple | present | our crater | moved |
| off_scar | present | no crater of ours, only vanilla's grey blast-mark smudge; checks: ours 0, Filth_BlastMark 1 | moved |
| all_off | nothing of ours | only vanilla's blast-mark smudge; S_ALL_OFF: ours 0, Filth_BlastMark 1, kick did not move | did not move |

So each switch removes its own part and leaves the rest drawn. With every switch off, nothing of Explosive Knockback's appears.

**Throws.** Judged from readings only, because the throw pictures show nothing (see Strange things). The readings show the same throw with the show on and off:
- T_SAME_THROW: on and off both read to-from (1,0), 1 cell, landed (1,0);
- T_SAME_MASS: 60.75 both;
- T_LIKE_PAD: offset (2,0) both.

**COULD NOT LOOK.**
- The ripple's switch: the ripple is a screen-bending motion. At the blast-tick shot it has not grown, and by `_settled` it has long gone. So off_ripple and all_on look alike in stills.
- "All on by default": a picture cannot show a default.
- The shake is judged from readings only.

## settings_scale_and_switch (the look part only): PASS for fire and flash and for scars; shake by readings; ripple COULD NOT LOOK
Look-part bar from the brief: each new show part switches off cleanly while the rest keeps working.

**Fire and flash.** off_fire drops the flash and fire, and the crater and shake still work.

**Scars.** off_scar drops our crater, and vanilla's own blast mark returns. The flash and shake still work.

**Shake.** By readings, off_shake stops only the shake: the flash and crater are still drawn.

**Ripple.** COULD NOT LOOK, as above.

## Polish (one line each; no ticket, blocks nothing)
- polish: none found in the switch-state pictures.

## Strange things no bar covers
**The four throw pictures are blank and byte-identical.**
- `throw_on_blast`, `throw_on_landed`, `throw_off_blast` and `throw_off_landed` all have md5 c2fbf8b45a81bafe255b91eb22471edc.
- They were taken at ticks 6304 to 7504, rect [14, 40, 80, 13].
- They show only bare soil, pebbles and one burrow-like hole at about lane cell (48, 7). There is no colonist, no shell, no flash and no scar.
- Yet the readings say a colonist was thrown 1 cell in each throw, and our flash should show in `throw_on_blast`.
- So the throw shots are a capture fault in the scene. The likely causes are a stale or cached capture of the 80 x 13 rect, or the colonist standing outside the rect. As a result the throw sameness cannot be seen, only read.
- It does not refuse the art bar, because the bar's promise is kept by the readings. It is owed to the scene script, `src/RimMandrake/ExplosiveKnockback/proof/scene_settings_sweep_show_switches.py` (the `throw_%s_blast` and `throw_%s_landed` shots).
- I did not fix it. Test-2 evidence: my brief forbids editing any other file, committing and running the game, so I lack the access to test a fix. The fix also falls in work whose verdict I must keep independent of.

**No vanilla flash in off_fire and all_off.** In both blast frames, vanilla's own explosion flash is also absent. Explosive Knockback hands vanilla's look back when fire is off: `suppressVanillaVisuals` is set only when our fire part is on (`RM_KnockbackShowPlan.cs`). The likely reason the flash is missing is that vanilla's FleckMaker only spawns flecks in the camera's view, and these shots are off-screen. A player watching in game would likely see vanilla's flash there. That is correct: the bar says Explosive Knockback draws no show, not that the blast is invisible.

**No game frames in this run.** The run has no `_screen` frames. So nothing in this run is checked against what a player sees on screen.
