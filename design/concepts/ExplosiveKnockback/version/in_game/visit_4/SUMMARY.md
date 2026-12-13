# ExplosiveKnockback 0.3.0 — in-game acceptance visit 4

Driver: detached run RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_FOUR_RUN_TWO (holder run-1797187506), game Steve2 (SteveDesktop).

## Progress
- 10:48 PST: bridge taken on Steve2; skeleton written; game-repair next.
- 10:52 PST: Steve2 was on a 37-mod list without ExplosiveKnockback (scene.open refused MOD_NOT_LOADED); swapped to tier explosiveknockback_visit (27 mods, modset_builder.py) and relaunched.
- 10:53-11:08 PST: all 9 owed checks ran once on Steve2 (scene.py accept --game Steve2, commit ee3f931a05, deployed mod_sha 4c25998edf): 9 of 9 scene.judge SUCCESS, every program row PASS. 7 rows written; sc_blast_show and sc_settings_sweep_show_switches wait on the fresh art judge.
- 11:15 PST: looking at the pictures: the storeroom scars paint across the west wall onto the ground outside (strange, MOD); fix batch after the judge.
- 11:25-11:35 PST: MOD fix batch (after the pass): new check sc_scar_inside_walls (scene + test table, a49ac4b22d) FAIL on 4c25998edf (a shell against a room's west wall drew a 7-wide scar, ground behind the wall 2 cells away); offline S_SCAR_INSIDE added to the blast-show selftest (red on a planted never-cut patch: 2 of 38 failing; green 0 of 37); fix b63ce3f3e8 (LayScar picks the largest size class whose half-width fits before the first cell the blast cannot see); redeployed (game-repair), sc_scar_inside_walls PASS (room 3 wide, planned 7; control 7).
- 11:30-12:27 PST: reran every check rerun_relation names on b63ce3f3e8. Three checks went red on their instruments and were repaired and shown both ways (below); the rest PASS.
- 12:27-13:00 PST: proof build onto Steve2's own install (testq/proof_build.py; Steve1 untouched): sc_save_in_air PASS, sc_walk_frames PASS; the labelled walk save made, re-saved on the release process, copied to ArchBig; release restored (game-repair; DLL md5 67230686 = repo).
- 13:15-13:30 PST: fresh read of the scene repairs (Codex reader, c6ee4d54b1): two test gaps repaired by the reader; both scenes rerun real PASS and planted FAIL.
- 13:33-13:42 PST: the pipeline's reader refused sc_gas_chain_pawn_on_cover (its reruns ran after tuned scenes in one process: SAVE_DIRTY/TUNED, and it claims no overlay) and the build match named sc_pawn_arc_sandbag_no_contact (its row's mod_sha predated its repair). Steve2 restarted; FlowWorks had moved on origin (scene.py refused WRONG_BUILD), so game-repair redeployed at c6ee4d54b1. First scenes of the fresh process: sc_storeroom_mortar_rebound_legs 13/13 and sc_gas_chain_pawn_on_cover 10/10, both untainted; sandbag 8/8.

## What ran (Steve2, tier explosiveknockback_visit, 27 mods; rows in rows.jsonl, evidence in evidence/)
The pass, on deployed 4c25998edf (before any fix): the 9 owed checks, 9 of 9 scene.judge SUCCESS, every program row PASS. Fresh art judge (Opus) KEEP yes on sc_blast_show and sc_settings_sweep_show_switches (evidence/art_judge_*.md).

After the fix (b63ce3f3e8), the newest row of each check:
- sc_scar_inside_walls (new decider of blast_show_crater_scar): PASS, row carries mod_fix (red rc 1 on 4c25998edf, green rc 0 on b63ce3f3e8).
- sc_storeroom_mortar_rebound_legs 13/13, sc_blast_show 28/28, sc_settings_sweep_show_switches 16/16, sc_pawn_arc_bruise_sizes 11/11, sc_lookup_sources 5/5, sc_gas_chain_pawn_on_cover 10/10: PASS.
- sc_blast_show: one scar changed with the fix (he_tile, a lone wall cell 2 east: Scorch 7 -> 5 wide). A new fresh art judge on the fixed-build pictures: KEEP yes; the room scar no longer reaches outside; he_tile acceptable (evidence/art_judge_scar_fix.md). sc_settings_sweep's scar defs are unchanged by the fix (same defNames in both runs), so its keep stands.
- sc_pawn_arc_sandbag_no_contact: first rerun FAIL, class HARNESS (the check counted Ignition's blast smoke RM_EyeSting as contact and left Crack out); repaired 97256daa92 + ef7fa1b3dc; planted --plant no_sandbag FAIL (6 rows), real PASS 8/8.
- sc_pawn_arc_carried_thing: first rerun FAIL, class HARNESS (V_HEAVY read the corpse at the lane's end, after the colonist had resumed its ordered haul and carried it 2 cells; the trace shows the job restart); repaired e5e0fc96ed (read on the drop tick) + 4363cd720a (SITE: the Muffalo survived one cut in a plant run; cut until dead); planted --plant light_limit_500 FAIL, real PASS 7/7. Then the fresh reader's repair c6ee4d54b1 (V_STACK_LAND also reads the stack's real cell): planted light_limit_5 FAIL (3 rows), real PASS 7/7.
- sc_pawn_land_on_pawn_sizes: first rerun FAIL, class HARNESS (the muffalo's share came as a Crack, which the check did not count); repaired 9e518661e1; planted --plant no_bruise FAIL (6 rows), real PASS 11/11. Then the reader's repair c6ee4d54b1 (INVALID, not FAIL, when the walker missed the cell): planted no_bruise FAIL (6 rows), real PASS 11/11.
- Also named by rerun_relation: sc_ied_flash_dust PASS (worst 0.01% flat grey, quicktest map); sc_scar_section_corner: program UNDECIDED (crater SE 0.48 of own, PASS needs 0.5), a fresh judge's look PASS (the crater is whole; a pale ground patch under SW lowers the ratio; evidence/look_scar_section_corner.md); sc_save_in_air PASS and sc_walk_frames PASS (-1.1% p99, 21 pairs) on the proof build of the fixed source.

red-seen: T_BLAST_SHOW_OFFLINE recorded (plant_scar_never_cut.patch). For the in-game deciders maturation.py red-seen refuses both kinds of patch: a C# plant needs a build and deploy ("prove the red by hand"; the hand proof is sc_scar_inside_walls' FAIL row on 4c25998edf) and a scene-switch plant edits the test itself. The planted live readings stand on each repaired row (repair.planted).

## Owed cases
- map_agreement (unrun.jsonl): PASS 125/125 in visit 3 on 996887ff7b; since then only proof scenes and this visit's scar change touch the mod, and map_agreement reads the knockback map, not the show: it stands.
- Blind cycle 1 F8: PASS in visit 3 (the proof build fails to compile on the plant); untouched since.
- L1-NK1 and L1-NK2 (bar inv_which_blasts, check sc_blast_kinds) and L1-NK3 (bar inv_weapon_ext_fields, check sc_lookup): covered by the visit-1 PASS rows, as visit 3 recorded; rerun_relation keeps them untouched.

## Strange things
9 rows in strange.jsonl: 8 explained (one is the MOD fault, fixed b63ce3f3e8), 1 filed (RIMMANDRAKE_TRACE_DEATHREST_RESEARCH_KEY_ONE_QUICKTEST_WORLD: a walk-save candidate from one quicktest world held a research key no def defines; not reproduced on 8 fresh worlds; not this mod). polish.md holds 4 lines.

## Walk save
EK_V030_VISIT4_WALK_20261213: visit 1's walk script (visit_1/scripts/walk_save.py) on the proof build of the fixed source, a fresh AridShrubland quicktest, a fresh process (settings changed from start: none). 21 stations, AFTER and START twins, 42 signs; every station labelled "changed since your last look". Station 14 (storeroom_bomb_pit) shows the indoor scar on the fixed build. A new save was owed: visit 1's AFTER sites hold scars the old build laid. The first candidate's map had giant plants over stations (discarded); the second candidate's load on the release process logged 2 errors from a stray research key (filed above), so it was loaded and re-saved at once from the release process (tick 16165, both carriers still in the air). Checks: walk_twins.py ok (42 signs, 21 aftermath each with its START twin); loaded on the release DLL: map ready, 2 carriers at load, 0 after 60 ticks, 0 error or warning lines after the load line (evidence/walk_save_final_load_clean.txt). Copied to ArchBig's Saves with its sign sidecar (md5 29ae1eed on both machines). Saves backed up first: D:\ClaudeWork\rimmandrake\backups\steve2_saves_before_ek_v4_walk_20261213T1228.

## Exit
```
ingame_rows: {sc_pawn_arc_carried_thing: pass, sc_pawn_arc_bruise_sizes: pass, sc_pawn_land_on_pawn_sizes: pass, sc_lookup_sources: pass, sc_pawn_arc_sandbag_no_contact: pass, sc_gas_chain_pawn_on_cover: pass, sc_storeroom_mortar_rebound_legs: pass, sc_blast_show: pass, sc_settings_sweep_show_switches: pass, sc_scar_inside_walls: pass, sc_save_in_air: pass, sc_walk_frames: pass, sc_scar_section_corner: pass, sc_ied_flash_dust: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\EK_V030_VISIT4_WALK_20261213.rws
exit_met: false
```

exit_met false: every check reads PASS on the fixed build, but the mod fix b63ce3f3e8 waits on its fresh reader (the steward writes fix_reviews.jsonl), and the walk build is read on Archmagi, where he walks (this run deployed nothing to ArchBig; it only copied the save into its Saves folder). Also on Steve2: D:\ClaudeWork\rimmandrake\instances\b\Saves\EK_V030_VISIT4_WALK_20261213.rws.

## What the pipeline's reader says (maturation.py next ExplosiveKnockback, 13:43 PST, on SteveDesktop)
- refused exit_met: the walk build is unreadable (read on archmagi, where he walks; this is stevedesktop): no in-game check counts until build_match.py reads it; the savegame C:\Users\Mandrake\...\Saves\EK_V030_VISIT4_WALK_20261213.rws is not on disk (from here: it is on Archmagi; ssh mandrake@archmagi-wsl md5sum read 29ae1eed841a9a91d0b18b9f1c63bee3, same as Steve2's copy).
- refused build_match: read 68 case(s), 0 count, 0 to run (none); 6 changed files under the mod that no in-game check declares (offline selftests, among them this visit's SelfTestShow/Program.cs; the offline T_BLAST_SHOW_OFFLINE runs it).
- refused steward_confirms: none in the request.
- checks to run in visit 4: 14, each with a PASS row of this visit; 54 keep their PASS from an earlier visit.
- Owed to the steward: the fresh read of the mod fix b63ce3f3e8 (fix_reviews.jsonl), and the walk build read on Archmagi.
