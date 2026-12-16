# DirectSun 0.1.0 in-game acceptance, visit 2 (ArchSmall)

Driver: detached run RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_VISIT_TWO_RUN_TWO, seat BENCH, game ArchSmall (Archmagi), mod list `mods__mandrake_rm_biomes__mandrake_rm_solarmirrors__mandrake_rut_weathersuite__ray1203_simplecamerasetting__void_charactereditor` (20 mods, md5 b68f79cb, all five expansions). Each row's game build 1.7.5028 rev893. The checks run through the quiet range (`range_live.py visit DirectSun --game ArchSmall --speed Superfast`, six scenes), after a COMPLETE rehearsal at the same inputs.

## What ran

- Earlier on Steve1 and ArchBig (rehearsals 1 to 13, 2026-12-12 to 14): the range's scene and harness faults were found and repaired scene by scene, test first (the notes of the item hold each one). ArchBig was taken by the Ignition night run, so the work moved to ArchSmall.
- Rehearsal 13 on ArchSmall read COMPLETE, 0 faults; the range fingerprint was stale at once (other runs changed the telemetry and the bridge client while it ran), so rehearsal 14 read COMPLETE and the visit followed (mod build bb1b9dba9b).
- Visit pass 1 (bb1b9dba9b): 17 of 19 checks PASS. Two FAIL, both classed HARNESS and repaired the same sitting, test first:
  - `sc_mountain_band_drawn`, `foil_drawn_shadows_off`: 3 cells stayed drawn with `renderedCrownShadows` off. Cause: the drawn layer has carried the real shade's lee cells since e8215e2d03, so the foil read lee cells as the band. The toy world reproduced "drawn cells 3" on the parent foil (red); the repaired foil reads the band's own count (`bandDrawn` 0) and puts the real shade's row off beside it (green).
  - `sc_air_heat_not_cooled`: the colonist in shade felt -0.04 C when the air fell 15 C. Cause (read with the diagnostic added for it): the shade tent makes a room; the tent cell stood at 36.2 C beside an outdoor 21.2 C, and the room follows the air hundreds of ticks late. The toy world's Forge got `room_lag` (parent red: fall 0.00 C, tent cell 45 beside 30; green on the fix: the row polls the cell until it follows the air, UNMEASURED if it never does).
- The owner-directed rework of the drawn real shade (7308c81534, 4223773b01: each caster's swept footprint) landed after pass 1. `rerun_relation.py --mod DirectSun` touched all 19 checks, so `build_state.md` was read again to 4223773b01 (the live gate refused two symbols that no longer exist; `mod_built.py check` reads BUILT), the game was redeployed (game-repair) and the range was rehearsed again.
- Rehearsals 15 to 17 on the new build found three more scene faults, each repaired test first: `scene_drawn_shade` mid read "lit cell drawn" at the cell one up-sun of the mast's centre (RM_LongShadeMast is 3 x 1, so that cell is its own footprint: `FOOT_HALF` names the mast); the band foil's empty read and the settings day's lost colonist did not repeat after diagnostics were added (the settings day now reads the census row, dead or not spawned, and the hediffs, and says UNMEASURED with them). Rehearsal 18 read COMPLETE.
- Visit pass 2 (1a7f384038, the build of the new drawing): 19 of 19 checks PASS; rows.jsonl holds one PASS row per check with the build identity (`build_match.py identity`), evidence `evidence/range_visit3_20261215.json`. The first pass's rows (17 PASS, 2 FAIL) stay above them; the newest row of each check counts.
- Landed: 99dd359e57, 1e93353205, f1bc679d82, 1a7f384038 (scene and selftest code; fresh_reader said "No paths need a fresh read"), 48f3169dd2 (build_state.md).

## Owed cases

- Owed from the blind challenge: none on record. Owed from the road back: none on record (`unrun.jsonl`).
- Red-seen records for the live deciders of `live_direct_sun_scenes.py` and `live_direct_sun_angle.py` (each needs a planted mod fault, a DLL build and a live run; visit 1 left it owed too). The toy world's planted faults (`selftest_live_direct_sun_scenes.py`, every one CAUGHT) are the offline proof; no `red-seen` row was written for the sc_ checks.
- The labelled walk savegame is built (2026-12-15, continuation 2): `src/RimMandrake/CreatureBehaviors/walk_build_direct_sun.py` stages seven stations on one fixed-sun Desert map (the casters and their lees, a mountain and its band with a half-and-half camp, a ridge, sand beside paving, a tree START and AFTER, the settings sign) and saves it; `walk_twins.py check` reads ok (7 signs, 1 aftermath with its START twin). `walk_stage.py DirectSun --game ArchSmall --rebuild` reads NOT READY: its fresh judge's look names defects, several of them the drawn shade's own art (the tent's halo, the mast's slab, the band's soft edge, the crown shade as a box) and the parasol and goggles art, which are the owner's. Exit stays unmet until that look reads READY or the Conductor decides the open art lines.
- Strange things: none seen outside the bars (`strange.jsonl` is empty).

## Exit
```
ingame_rows: {sc_sun_by_height: pass, sc_sun_stands_still: pass, sc_cover_at_two_heights: pass, sc_lee_of_solids: pass, sc_creature_lee_moves: pass, sc_crown_disc_and_felling: pass, sc_mountain_bulk_and_height: pass, sc_mountain_band_drawn: pass, sc_crops_in_shade: pass, sc_panels_in_shade: pass, sc_readouts_name_cause: pass, sc_animals_dash: pass, sc_colonist_shade_path: pass, sc_sand_glare: pass, sc_air_heat_not_cooled: pass, sc_settings_each_off: pass, sc_whole_mountain_camp: pass, sc_band_takes_heat_and_light: pass, sc_drawn_shade: pass}
strange_open: 0
savegame: D:\ClaudeWork\rimmandrake\instances\b\Saves\DIRECTSUN_0.1.0_WALK_REBUILT_20261215_162335.rws
exit_met: false
```
