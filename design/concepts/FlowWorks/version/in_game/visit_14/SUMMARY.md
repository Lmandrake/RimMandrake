# FlowWorks 0.1.0, in-game acceptance visit 14 (ArchBig, Archmagi)

Driver: detached BENCH run, item RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_ACCEPTANCE_VISIT_FOURTEEN. Started 2026-11-28 5:47 PM PST.

## Progress

- 17:51 PST: item claimed, bridge on ArchBig taken. 20 checks already read PASS on Steve1 (testq, mod_sha 5d68be6e66);
  9 Steve1 chain readings are COULD NOT LOOK. FlowWorks source on main is dabe3e0b12 (64 commits after 5d68be6e66).
  Next: deploy dabe3e0b12 on the small list, then `build_match.py check` names the rows to run again.
- 17:55 PST: build_match: 0 of the Steve1 rows count, 40 to run. All 40 run here on ArchBig, flowworks_list (21 mods).
- 18:05 PST: sc_sluice FAIL twice on dabe3e0b12 (water past a shut sluice in an east-west canal). Cause, measured: the sluice
  kept Rot North (seals its north edge) until the camera drew it, then turned East. MOD fix 0d9afb2923: SealPanel reads
  DoorUtility.DoorRotationAt. Redeployed, ArchBig restarted; sc_sluice PASS 6/6 on 0d9afb2923.
- 18:25 PST: sc_pit_reads UNMEASURED: its own declared Pirate arrived beside Pyrelands' one-time ThreatSmall letter "No water
  here" (dry calm site), and clockgate refused to resume. HARNESS repair in extension_proof.py (SITE_NOISE expected
  disturbance; offline selftest_extension_proof_site_letter.py red then green). Live: real build PASS 7/7; planted
  superdeepCaptureEnabled off: pit_captures_hostile FAIL 0/3.
- 18:34 PST: sc_canal_fire FAIL: the burned-out tar run leaves no ash. Cause, measured by one change: Pyrelands'
  Patch_FilthMaker_NoAshOnAsh refuses Filth_Ash on non-floor ground of any sandstorm-free map; pyrelandsEnabled off: ash 6,
  PASS. Filed RIMMANDRAKE_KEEP_VANILLA_ASH_OFF_ONLY_PYRELANDS_GROUND (other-mod).
- 18:44 PST: 12 concept scenes PASS on 0d9afb2923 (fill_front, one_surface, trench_cover_pawns, toss_flame, geyser_tub,
  islands_walker, coating_wash, source_draws, source_refills, walk_reload, walk_switch, walk_second_order).
- 19:10 PST: 29 of 40 PASS on 0d9afb2923 (ArchBig, flowworks_list, 21 mods). Session stops here; this item stays open.
- 19:25 PST (continuation 1): main moved: 876a89c33b reverted the kernel's pond exchange (464e69c624) and b64cc742a1 made
  sc_one_surface judge a 1x1 pond on a 400-square canal in dL. Deployed FlowWorks 13d96efe98 on ArchBig (flowworks_list, 21
  mods), ArchBig restarted 19:28. rerun_relation.py --old 0d9afb2923 --new 13d96efe98: 36 of 40 checks touched, 1 with no
  readable relation; every check runs again on 13d96efe98. scene_tank_port_first_hose and scene_ladder_weight need no edit:
  `scene.py accept --game ArchBig` names the game over the script's GAME.
- 20:13-21:00 PST: Test Pilot sitting on sc_one_surface's pond fault (RIMMANDRAKE_SETTLE_FLOWWORKS_SMALL_POND_ON_LONG_CANAL_LIVE).
  Measured on a no-band DLL: the 1x1 pond's square goes to mud under the 1 cm film (receded 1, active 0) and leaves the flow
  kernel; return leg on: a 9-pulse cycle 49..445 dL; return leg off: the pond frozen at 198 dL. MOD fix 1d19197cd4, then
  harness repairs 64fd1f6230 (concept_scenes inside the dry-land letter's expected disturbance), f4f885e56b (covered pit reads
  a spike kill), add95e7ade (slime lanes scaled by MoveSpeed). Every check ran again on the fixed builds.
- 00:30 PST: 33 of 40 PASS rows on 64fd1f6230 / add95e7ade (rerun_relation: 64fd1f6230 -> add95e7ade touches only sc_slime
  and sc_covered_pit, both rerun). Session stops; the item stays open (LEFT OPEN note).
- 00:47 PST (continuation 2): bridge on ArchBig taken 00:54. The Conductor's biomes deploy (ash fix cffdcdf2a8) had not
  landed: FireEcologyHook.dll was locked by the running game (on disk 11/27). ArchBig stopped, biomes deployed (4 files,
  VERIFIED in sync), ArchBig relaunched 00:59 on flowworks_list (21 mods), FlowWorks in sync at 1d19197cd4. Next: the tank port
  fixture (scene_tank_port_first_hose_stage.py), sc_canal_fire on the ash fix, then the owed list.
- 01:02-01:41 PST: sc_tank_port_first_hose HARNESS repaired (23327ddc84, 9d72a529d6): its hose lays and battery charges
  moved to scene_tank_port_first_hose_stage.py, which saved FLOWWORKS_TANK_PORT_FIXTURE and its planted twin on ArchBig; on a
  fresh process the accept read SUCCESS, counts_for_bar True, stamps [] (run_925287cea1); --plant second_hose_uncoupled read
  MOD FAILURE (run_8ac6679197).
- 01:50-02:14 PST: new check sc_tar_sheet_fire (tar_sheet_fire_live.py, kind B, budget 3; the Conductor's call on polish
  line RIMMANDRAKE_RECORD_TAR_SHEET_FIRE_UNSEEN_OFFLINE and the unrun check of RIMMANDRAKE_SLOW_TAR_FIRE_IT_WENT_UP_IN_A_WHOOSH).
  Real build: SUCCESS on run 1. Planted DLLs on ArchBig: PF_SHEETFIRE_TAR_FIRE_BESIDE_LIGHTS_AT_ONCE red on row (a),
  PF_SHEETFIRE_TAR_CATCHES_EVERY_CHECK red on row (c); the real DLL redeployed (mod_hash 3a4edf20 again). sc_canal_fire PASS
  on the Pyrelands ash fix (ash 6).
- 02:26-03:05 PST: tier swaps on ArchBig for the checks his saves and the EK proof build need: evening_20261113 (23 mods):
  OL_OWNER_LOOK_READS 1629/1629 on the big-pit series, PIT_LOOK_1114_LIVE 19/19 on his sitting save; fw_gss_sitting (16 mods):
  sc_lake_endless PASS, sc_river R1 MATCHES 3/3 (R3, R4 also read); explosiveknockback_visit (26 mods, EK built with
  RmProofs=true, the release DLL put back after): LCB 4/4. HARNESS fix 5bf95edd12: four scripts loaded the D: mirror's bridge
  client, whose changing calls the driver lock refused.
- 03:05-03:40 PST: back on flowworks_list. The labelled walk save FLOWWORKS_WALK_VISIT14_20261129 staged by walk_map.py on the
  calm site under save_guard (VERIFIED: no keeper changed, 480 keepers backed up): 85 stations, each with a sign book; every
  sign leads with its look label (look_changed_labels: no earlier look recorded for FlowWorks, so all 85 read new); walk_twins
  check ok (0 aftermath). WATER_ONE_SURFACE_LIVE PASS (4/4) on the visit-13 walk save whose squares it reads. sc_one_network
  rerun on its new litres scene (af880e57d7) PASS. The sunk-body unrun item PASS (east body at 196.25, west at 194.75).

## What ran, what failed, what was done

- Game: ArchBig (Archmagi). Walk tier flowworks_list (21 mods, all five DLC); FlowWorks deployed 1d19197cd4 (DLL), mod_hash
  sha256:3a4edf20 on every counted row (the planted DLLs of the tar-sheet red runs were replaced by the real one, hash read
  back). The Pyrelands ash fix cffdcdf2a8 deployed with the composed biomes mod at 00:58 (the Conductor's deploy had not
  landed: the running game locked FireEcologyHook.dll).
- PASS [measured]: 41 of 41 stage-6 checks, the last row of each PASS with the site checked (40 of the table plus the new
  sc_tar_sheet_fire). FAIL: 0. UNMEASURED: 0. build_match.py check: 41 count, 0 to run.
- sc_one_surface: MOD, fixed in the sitting, 1d19197cd4 (continuation 1). Red: FAIL on 13d96efe98 (367 dL). Green: PASS on
  1d19197cd4. Offline case Pond_bed_return_leaves_a_pond_with_water_to_the_kernel red on the parent, green on the fix.
  Fresh reader: RIMMANDRAKE_READ_FIX_1D19197CD4_WITH_FRESH_EYES (the exit waits for its fix_reviews.jsonl line).
- HARNESS repairs, each shown red and green: sc_hole_prison 64fd1f6230 (planted --abort FAIL, real PASS); sc_covered_pit
  f4f885e56b (pit_no_spikes red-seen, real PASS); sc_slime add95e7ade (slime_is_water FAIL 1189 vs 1133, real PASS);
  sc_tank_port_first_hose 23327ddc84 + 9d72a529d6 (the staging moved into fixture saves; --plant second_hose_uncoupled MOD
  FAILURE run_8ac6679197, real SUCCESS counts_for_bar True stamps [] run_925287cea1).
- New check sc_tar_sheet_fire (a8475a09a1, kind B, budget 3; decides canal_fire_burns_back and inv_fire with sc_canal_fire):
  real build SUCCESS on run 1; planted DLLs on ArchBig: PF_SHEETFIRE_TAR_FIRE_BESIDE_LIGHTS_AT_ONCE red on row (a),
  PF_SHEETFIRE_TAR_CATCHES_EVERY_CHECK red on row (c). Offline: selftest_tar_sheet_fire_live.py 7 cases, red on a planted
  verdict. The Conductor's polish line RIMMANDRAKE_RECORD_TAR_SHEET_FIRE_UNSEEN_OFFLINE removed, as the call asked.
- sc_canal_fire: PASS on the ash fix (flames 6 -> 6 -> 0, ash 6, nothing alight).
- APPARATUS fix 5bf95edd12 (no check's criterion changed): big_pit_scene, owner_look_regressions, geyser_pit_scene and
  pit_look_1114_live now read Utils from their own clone, not the D: mirror.
- walk_map.py: every station sign carries its look label (rule 2f) and the save records look_cells/<save>.json; a removed-cell
  note with no notes sign is a NOTE that fails the stage, never dropped.
- sc_hung_bridge run 1 (UNRESOLVED, 0d9afb2923) classed APPARATUS FAULT (continuation 1). sc_moat_walkers 19:49 and sc_slime
  23:46: APPARATUS FAULT (WSL could not start python.exe).
- Tier swaps for the checks bound to other lists (each row carries its tier): OL_OWNER_LOOK_READS and PIT_LOOK_1114_LIVE on
  evening_20261113 (his look saves were made on it; on flowworks_list the sitting save logged 'Could not resolve cross refs');
  sc_lake_endless and sc_river on fw_gss_sitting; LCB_LIT_CHEMFUEL_BLAST_THROWS on explosiveknockback_visit with the EK proof
  build. ArchBig is left on flowworks_list with the walk save loaded.

## The owed cases

- Blind challenge cycle 5 plants: PF_SHEETFIRE_TAR_FIRE_BESIDE_LIGHTS_AT_ONCE and PF_SHEETFIRE_TAR_CATCHES_EVERY_CHECK: seen by
  sc_tar_sheet_fire rows (a) and (c) [measured, planted DLLs]; sc_canal_fire (a dug channel) would not have seen them [measured
  by reading its staging]. PF_SHEET_CALLER_CROP_NEVER_KILLED: no check drowns a crop [measured by reading the commands].
  PF_SPRINK_* / PF_FAUCET_* (line style): sc_sprinkler_pump and sc_faucet_drink read the net and the drink, not the line look
  [guess ~80%]; a misspelt comp class would fail the def load, and this visit's loads logged none [guess ~70%: Player.log not
  searched for it].
- Lane-1 UNSETTLED rows: each settled by its scene's PASS row on this build.
- unrun.jsonl: RIMMANDRAKE_SLOW_TAR_FIRE_IT_WENT_UP_IN_A_WHOOSH: run as sc_tar_sheet_fire (the strips' race and the fire beside
  tar), SUCCESS; its check sc_canal_fire PASS on this build. RIMMANDRAKE_SHIFT_SUNK_BODY_OFF_THE_EAST_PIT_WALL: run as
  sunk_body_pit_walls_live.py, PASS 2/2; pawn_in_liquid_matrix.py stage+read: lying rows 86/94 PASS, the other 8 kinds not on
  flowworks_list (no pawn staged).

## What the exit still waits for

- Two lines of `fix_reviews.jsonl`, one for each mod fix made in the sitting, written by the steward run that reads this
  visit (the brief gives this file to the steward, never to the driver):
  - 1d19197cd4 (FlowWorks, sc_one_surface): its fresh reader RIMMANDRAKE_READ_FIX_1D19197CD4_WITH_FRESH_EYES closed at
    51e4cbe739, nothing significant (all 8 files READ-CLEAN).
  - cffdcdf2a8 (the Pyrelands ash rule in the composed biomes mod, sc_canal_fire): its fresh reader
    RIMMANDRAKE_READ_FIX_CFFDCDF2A8_WITH_FRESH_EYES closed at fa38094df1. The sc_canal_fire PASS row carries its `mod_fix`
    (red: the 00:13 FAIL on the old FireEcologyHook.dll; green: the 02:14 PASS on cffdcdf2a8).
- `maturation.py next FlowWorks` (03:55 PST): exit tests passing order, version, hold, build_match, unrun_run; refused only
  exit_met, for this block's false and those two review lines.

## Exit
```
ingame_rows: {sc_dig_and_read: pass, sc_dig_finds: pass, sc_fill_front: pass, sc_fill_tiers: pass, sc_one_surface: pass, sc_source_draws: pass, sc_source_refills: pass, sc_lake_endless: pass, sc_canal_fire: pass, sc_slime: pass, sc_pawn_height: pass, sc_pit_reads: pass, sc_covered_pit: pass, sc_ways_out: pass, sc_sluice: pass, sc_hose_look: pass, sc_one_network: pass, sc_trench_cover_pawns: pass, sc_hung_bridge: pass, sc_ice: pass, sc_river: pass, sc_pit_crowd: pass, sc_moat_walkers: pass, sc_hole_prison: pass, sc_toss_flame: pass, sc_islands_walker: pass, sc_walk_reload: pass, sc_walk_switch: pass, sc_walk_second_order: pass, sc_sprinkler_pump: pass, sc_faucet_drink: pass, OL_OWNER_LOOK_READS: pass, sc_geyser_tub: pass, sc_coating_wash: pass, PIT_LOOK_1114_LIVE: pass, WATER_ONE_SURFACE_LIVE: pass, LCB_LIT_CHEMFUEL_BLAST_THROWS: pass, sc_ladder_weight: pass, sc_tank_port_first_hose: pass, LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE: pass, sc_tar_sheet_fire: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\FLOWWORKS_WALK_VISIT14_20261129.rws
exit_met: false
```
