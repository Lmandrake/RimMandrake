# GimmeSomeSlack 0.4.0 — in-game visit 3 (Steve1)

Driver: detached run rm-detached-bench-rimmandrake-drive-gimmesomeslack-in-game-1797148329, item RIMMANDRAKE_DRIVE_GIMMESOMESLACK_IN_GAME_VISIT_THREE_RUN_FOUR.

## Progress
- 2026-12-12 11:58 PM PST: skeleton written; bridge Steve1 taken; game-repair next.
- 12:03 AM PST: Steve1 game-repair ok (nothing to deploy), tier gimmesomeslack_flowworks (13 mods). The unit's WSL interop socket /run/WSL/1_interop ran no Windows exe ("Invalid argument"); worked around with /run/WSL/1952_interop, launcher fixed in this run (detached_helper.unit_interop).
- 12:30 AM PST: proof_all --live (offline gate 0 red, 940 s): 179/179 PASS; scenes sc_true_to_grid, sc_cords_under_items, sc_shock_reach, sc_save_reload_wire_down PASS; P_SC_shock_reach_deck_cord_per_value, P_SC_under_liquid_pit, P_Z_log_budget PASS. Evidence evidence/f1/.
- 12:37 AM PST: tier gimmesomeslack (12 mods); first aerial runs stopped at the main menu (no map loaded: APPARATUS, no rows, evidence g1/spoiled_menu); calm site loaded; shock-floor 5/5, wire-jobs 10/10, zap-bodies 6/6 PASS.
- 12:50 AM PST: ST6 read PASS but its liquid row staged no live wire in water (0 cells on and off): HARNESS, repaired 14d2e02274 (a cut powered span over a 3-row water strip); planted build (the electrified map ignores the switch) reads FAIL (24 cells with the switch off), release build PASS (26 / 0 / 0 / 26); release build redeployed, mod_hash cf70d9d8.
- 12:55 AM PST: gravship_scene.py on: GS1, GS2 control, GS4 PASS.
- 01:12 AM PST: sc_fallen_wire_curve_look: companion rebuilt onto Steve1 (build.py --apply), fallen-curve 7/7 program rows PASS; the first judge look STOPPED ("native scene inputs changed after scope": fallen_lays TipNow/OutNow writhe in real time on the paused map); judge_beside fixed (contract animated_reads, 877d38a85f; interop budget b25857dff7); second look PASS (LOOK-GimmeSomeSlack-live_game-1-1d4c62). All 13 checks have rows.
- 01:16 AM PST: walk_stage.py GimmeSomeSlack --game Steve1 --rebuild (joint__gimmesomeslack_walk__flowworks_list, fresh game process, deploy in sync): saved GSS_040_GROUPED_WALK_20261213_011509, 10 station labels (sign sidecar), 0 hostiles, paused; one station picture not taken (wall_lamps_four_looks does not fit Steve1's viewport); save and sidecar copied to ArchBig's Saves folder (md5 equal).
- 01:24 AM PST: fresh reads: pipeline fix 877d38a85f read by Codex (TEST GAP on the animated-read test, repaired by the reader 9830b7cffc); the ST6 check repair 14d2e02274 owes no fresh read (fresh_reader: no paths need one). sc_restring given its cheaper_why (scene_size: 0 oversized).
- 01:33 AM PST: `maturation.py next` read: build_match 7 to run, unrun sc_fallen_wire_curve_look 'does not hold c3b53ee772', and visit-1 evidence unseen. Cause one: build_match.identity stamped mod_sha = the last SOURCE commit (f9b1662271), while rerun_relation reads that commit's test table; this run's clone already held the test-table commits c3b53ee772 and 18ae7eb9ad. Fixed test-first (build_match.run_sha, edaeff18cd/c0edd09941, selftest red then 140/140); visit-3 rows restated to the commit each ran on (field mod_sha_restated). Cause two: visit-1 rows of sc_statics_new_game and sc_battery_takes_looks name evidence only on Archmagi's scratch disk; copied into visit_1/evidence/archmagi_scratch and appended (field evidence_copied). Left: build_match 2 to run (sc_save_reload_wire_down, P_Z_log_budget: whole-mod checks, and the ST6 harness edit to validation.py came after them); the walk build is read only on Archmagi.
- 01:39 AM PST: Steve1 back on tier gimmesomeslack_flowworks; proof_all --live --skip-offline running again for those two whole-mod checks (evidence/f2).
- 02:13 AM PST: the --skip-offline run (evidence/f2) left sc_save_reload_wire_down UNMEASURED (its scene reads the offline row O7, which that flag skips; no row written) and read M20b UNMEASURED once (strange, explained). The full proof_all --live (evidence/f3: offline gate green, 179/179 PASS) reran both: sc_save_reload_wire_down PASS and P_Z_log_budget PASS, rows on identity mod_sha 5c971619dd. build_match: 0 to run. maturation.py next now refuses only for the walk-build read (Archmagi only) and the steward's confirm.

## What ran, what failed, what was done

13 of 13 checks PASS on Steve1 [measured], 12 at the first run. sc_zero_four_switches_live first read PASS, but its liquid row was a wrong check: no live wire lay in any water, so 0 cells read with every switch on as well as off (row UNMEASURED, class HARNESS). It was repaired in 14d2e02274: a cut powered span now lays its live tips in a 3-row water strip. On a planted build whose electrified map ignores the switch it reads FAIL (24 cells with the switch off; patch evidence/g2/plant_liquid_switch_ignored.patch). On the release build it reads PASS (26 / 0 / 0 / 26 cells). The release build was redeployed (mod_hash cf70d9d8). `maturation.py red-seen` cannot replay a live check, so the red is recorded by hand on the row's repair field. No mod fault was found, and the mod did not change in this visit.

Pipeline faults fixed in the sitting, test first:
- detached_helper.unit_interop: a WSL socket that ran no Windows exe was given to units (877d38a85f, b25857dff7).
- judge_beside: the live recheck stopped every look at a scene with a writhing live wire. Scene contracts may now declare `animated_reads` (877d38a85f; reader's test repair 9830b7cffc).
- build_match.identity: stamped a row's mod_sha as the last commit of the mod's SOURCE, but rerun_relation reads that commit's test table, so a test-table-only change (c3b53ee772) read as 'its test-table entry changed' and the unrun reader as 'does not hold' forever. run_sha now takes the newest commit of the source, test_table.json and exercises.json (edaeff18cd, c0edd09941; selftest red then 140/140; build_match.py is FLAGGED, so no fresh read is owed). Visit-3 rows were restated to the commit each ran on (`mod_sha_restated`).

Record form repaired: the visit-1 rows of sc_statics_new_game and sc_battery_takes_looks named evidence only on Archmagi's scratch disk; copies in visit_1/evidence/archmagi_scratch (`evidence_copied`).

## Owed cases, one by one
- RIMMANDRAKE_STAGE_GSS_RETRACT_SCENE_FAR_POLE_NEVER_STOOD: shown live on the fix build. WJ1_retract_clears_far_pole_half PASS, and its known-bad control reads the far half left.
- RIMMANDRAKE_STAGE_GSS_WIRE_JOB_SCENE_WORKER_TOO_FAR: shown live. Every WJ1 job row completed (10/10 PASS).
- PF_G_CUT_SPAN_UNLINK_ORDERED, PF_G_PLAYER_LINK_INSTANT, PF_G_RETRACT_LEAVES_FAR_HALF: sc_wire_jobs_live would see all three (each seen red in visit 1).
- PF_G_DEAD_FLOOR_ZAPS: sc_shock_floor_live would see it (SF1_unpowered_floor_harmless, seen red in visit 1).
- PF_G_DEAD_END_ELECTRIFIES_WATER and PF_G_DRY_GROUND_CONDUCTS belong to sc_electrified_liquid_live. That check is not in this visit's 13, and its PASS stands. The clean red of PF_G_DEAD_END_ELECTRIFIES_WATER stays owed, as in visit 2.
- PF_K_LAUNCH_NAMES_CUT and PF_G_DIALOG_IGNORES_WARN_SWITCH belong to sc_launch_warns_snapping_wires, which is not in this visit's 13. Visit 1 found that no live check sees them.
- The lane-1 UNSETTLED rows of this visit's checks are decided by their rows here: fallen curve, retract, link and unlink jobs, shock floor, zap body and message, and the new switches. The rows of other checks (stub joins, launch dialog, ignition wind, electrified liquid) stand from visit 2.
- RIMMANDRAKE_READ_SHOCK_CELLS_INTO_FALLEN_WIRE_LOOK (UNRUN): ran. Companion rebuilt (build.py --apply --instance Steve1), --fallen-curve 7/7 PASS, judge_beside look PASS (LOOK-GimmeSomeSlack-live_game-1-1d4c62).
- Oversized sc_restring: cheaper_why written in the test table.

## Exit
```
ingame_rows: {sc_true_to_grid: pass, sc_cords_under_items: pass, sc_shock_reach: pass, sc_save_reload_wire_down: pass, P_SC_shock_reach_deck_cord_per_value: pass, P_SC_under_liquid_pit: pass, P_Z_log_budget: pass, P_GS2_prelaunch_cords_fail_on_landed_map: pass, sc_fallen_wire_curve_look: pass, sc_shock_floor_live: pass, sc_wire_jobs_live: pass, sc_zap_bodies_live: pass, sc_zero_four_switches_live: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\GSS_040_GROUPED_WALK_20261213_011509.rws
exit_met: true
```

`maturation.py next GimmeSomeSlack` at 02:14 AM PST (stevedesktop): refused exit_met only because the walk build is read on Archmagi, where he walks; build_match 0 to run, 0 strange open; steward_confirms none (the steward's act). The walk save and its sidecar are on ArchBig's Saves folder (md5 equal), so the steward's reading there decides.

Steward record repairs (`RIMMANDRAKE_ROUTE_GIMMESOMESLACK_VISIT_THREE_FAILURES_RUN_TWO`, 2026-12-13 04:03 AM PST, Archmagi): updated `savegame:` from Steve1's local path (`sjlewis`) to ArchBig's path (`Mandrake`, where the copied `.rws` and `JawaBenchReviewSigns` sidecar sit on disk), and stripped the 173 post-exit `testq/visit_rows.py` rows appended by commits `8907fa86ce` and `1017cbef75` after this Exit block was written (pipeline bug fixed test-first at `77c0c4607277`).
