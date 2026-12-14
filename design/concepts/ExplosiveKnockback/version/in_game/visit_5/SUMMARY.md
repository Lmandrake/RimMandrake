# ExplosiveKnockback 0.3.0 — in-game acceptance visit 5

Driver: RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_FIVE_RUN_TWO (detached, BENCH), game Steve3 (SteveDesktop), started 2026-12-13 20:21 PST.

## Progress
- 20:21 bridge taken on Steve3; skeleton written; game-repair next.
- 20:25-20:36 game-repair: the first run (direct) restarted Steve3 and was cut by its 540 s timeout; under waitalive.py it was refused "held by another run" (its own driver's take): pipeline defect, game_lock.claim ignored an inherited take (RM_HOST_GUARD_GEN). Fixed test first in this clone (selftest_game_lock t_a_claim_under_an_inherited_take_is_reentrant red, then green); game-repair then read ok (nothing to deploy).
- 20:37 Steve3 swapped to tier explosiveknockback_visit (27 mods), stage save RM_Stage_ExplosiveKnockback copied from Steve2's Saves, relaunched. rerun_relation: all 14 owed (RM_KnockbackShow.cs changed).
- 20:43-21:05 scenes on Steve3 (commit a014e784a7): carried_thing 7/7, bruise_sizes 11/11, land_on_pawn 11/11, lookup_sources 5/5, sandbag 8/8 (overlay scenes, stamps TUNED from their own overlay); restart; then fresh process: gas_chain_pawn_on_cover 10/10, rebound_legs 13/13, scar_inside_walls 4/4 (stamps none). All scene.judge SUCCESS.
- 21:05-21:12 sc_blast_show 28/28 and sc_settings_sweep_show_switches 16/16 (overlay scenes); three fresh Opus judges (rm-judge, captures + bars only): blast show KEEP yes (7 bars), switches KEEP yes, scar corner look PASS.
- 21:11-21:14 sc_ied_flash_dust: first run on the stage map read UNMEASURED (z 110 off-map; my map choice), rerun on a quicktest PASS (worst 0.01%); sc_scar_section_corner: Crater PASS, Scorch UNDECIDED 0.46, the look decided PASS.
- 21:15-21:40 proof build onto Steve3's own install (testq/proof_build.py): sc_save_in_air PASS (5/5), sc_walk_frames PASS (+3.3%, 21 pairs), map_agreement 125/125; F8 planted again (CS0117, proof build fails) and reverted; release restored by game-repair (state ok, DLL md5 4495e396, every list mod current).
- 21:40 18 rows written (maturation.py visit-row). 21:42-22:00 the strange brown squares under burning vent gas: six experiments, drawer not found, filed.

## What ran (Steve3, tier explosiveknockback_visit, 27 mods; scene commit a014e784a7, EK source b3a52cd89f)
The pass ran every one of the 14 checks once on an unchanged mod; no mod fault was found, so no fix batch ran and the mod did not change in the sitting.
- Release build, scene.py accept --game Steve3: sc_pawn_arc_carried_thing 7/7, sc_pawn_arc_bruise_sizes 11/11, sc_pawn_land_on_pawn_sizes 11/11, sc_lookup_sources 5/5, sc_pawn_arc_sandbag_no_contact 8/8, sc_blast_show 28/28 (+ art judge KEEP yes), sc_settings_sweep_show_switches 16/16 (+ art judge KEEP yes): all scene.judge SUCCESS; these five plus the two show scenes run under their own declared settings overlay (stamps SAVE_DIRTY/TUNED).
- First in a fresh game process (they claim no overlay): sc_gas_chain_pawn_on_cover 10/10, sc_storeroom_mortar_rebound_legs 13/13, sc_scar_inside_walls 4/4, all SUCCESS with no stamps (counts_for_bar true). The earlier gas-cover run in the tuned process has its own UNMEASURED row (APPARATUS FAULT, spoiled_by the driver's order).
- Quicktest map: sc_ied_flash_dust PASS (after one UNMEASURED run on the too-small stage map); sc_scar_section_corner PASS by the fresh judge's look (evidence/look_scar_section_corner.md).
- Proof build: sc_save_in_air PASS, sc_walk_frames PASS (mod-on p99 40.7 ms vs mod-off 39.4 ms, +3.3%, limit +10%).

Failed lines: none. UNMEASURED lines: two, both spoiled runs with a valid PASS run beside them (no class: the checks and scenes are right; the driver chose the process and the map).

## Owed cases
- map_agreement (unrun.jsonl, RIMMANDRAKE_RESCUE_KNOCKBACK_PAST_CEILING_CYCLE_SIX): run this visit, 125 of 125 agree, row map_agreement PASS (on the 27-mod small list, not the old 34-mod line).
- Blind cycle 1 F8: planted again (visit 3's patch still applies): the proof build fails with CS0117, so the in-game route would see it; real proof build rc 0. Row F8 PASS.
- L1-NK1, L1-NK2 (bar inv_which_blasts, check sc_blast_kinds) and L1-NK3 (bar inv_weapon_ext_fields, check sc_lookup): covered by their standing PASS rows from visit 1; rerun_relation keeps both checks untouched by the change since, so they were not rerun.

## Beyond the checks
Pictures looked at: ied_dust_v5_4 (flash, no grey dust), carried_thing light_after, gas cover lit/after (twice), the judges read every blast-show and switch picture. strange.jsonl: 4 rows, 3 explained, 1 filed (RIMMANDRAKE_IDENTIFY_BROWN_SQUARES_UNDER_BURNING_VENT_GAS: hard-edged brown cell squares where the vent gas burns; not EK's, drawer unknown after six experiments). polish.md: the judges' non-blocking notes.

## The walk save
No new save was owed by this visit: the 0.3.0 walk save EK_0.3.0_WALK_REBUILT_20261213_193944 was built on ArchBig at 19:39 by walk_build.py with the fix that this visit's change carries (ed6b9479fe; the later b3a52cd89f only adds a refusal for incomplete signs), and the mod did not change in this sitting. walk_twins.py check: ok, 8 station signs, 2 aftermath stations each with its START twin (evidence/walk_twins_check.txt). md5 9df2184f on ArchBig; a copy is in Steve3's Saves (D:\ClaudeWork\rimmandrake\instances\c\Saves\EK_0.3.0_WALK_REBUILT_20261213_193944.rws). The 0.2.0 throw stations stand on EK_V030_VISIT4_WALK_20261213 (ArchBig), as walk_stage.json says.

## Pipeline defect fixed in this run
game_lock.claim did not honour an inherited take (RM_HOST_GUARD_GEN), so maturation.py game-repair under waitalive.py read the visit's own game "held by another run". Fixed test first (selftest_game_lock t_a_claim_under_an_inherited_take_is_reentrant, red then green), landed a014e784a7.

## Exit
```
ingame_rows: {sc_pawn_arc_carried_thing: pass, sc_pawn_arc_bruise_sizes: pass, sc_pawn_land_on_pawn_sizes: pass, sc_lookup_sources: pass, sc_pawn_arc_sandbag_no_contact: pass, sc_gas_chain_pawn_on_cover: pass, sc_storeroom_mortar_rebound_legs: pass, sc_blast_show: pass, sc_settings_sweep_show_switches: pass, sc_save_in_air: pass, sc_walk_frames: pass, sc_scar_section_corner: pass, sc_ied_flash_dust: pass, sc_scar_inside_walls: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\EK_0.3.0_WALK_REBUILT_20261213_193944.rws
exit_met: true
```

## What the pipeline's reader says (maturation.py next ExplosiveKnockback)
- On SteveDesktop (22:01 PST): refused exit_met and build_match only because the walk build and the savegame are read on Archmagi ("the walk build is read on archmagi, where he walks; this is stevedesktop").
- On Archmagi (~/rm/dispatch at 3e4c2ef3e0, which holds this visit's landing 2c174fc163; 22:03 PST): "exit tests passing: order, version, hold, road_back_items, exit_met, build_match, unrun_run"; "in-game visit 5: ... exit met: 68 of 68 in-game checks PASS on checked sites; ... strange things all explained or filed; savegame C:\Users\Mandrake\...\EK_0.3.0_WALK_REBUILT_20261213_193944.rws"; refused only steward_confirms (none in the request). The Conductor advances with --steward-confirms.
- The pipeline fix a014e784a7: fresh_reader.py read reported "No paths need a fresh read." No mod fix was made, so fix_reviews.jsonl is not owed.
- Steve3's bridge released 22:05 PST; Steve3 left running on the release build, tier explosiveknockback_visit.
