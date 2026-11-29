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

## What ran, what failed, what was done

- Deployed and loaded on ArchBig, tier flowworks_list (21 mods, all five DLC): FlowWorks 1d19197cd4 (DLL; 64fd1f6230,
  f4f885e56b and add95e7ade change only northstar scripts, not deployed). ArchBig restarted 19:28, 20:13, 20:41 and 00:20.
- PASS [measured]: 32 counted (19 concept scenes on 64fd1f6230; 8 extension chains, sc_ways_out, sc_pit_crowd,
  sc_hung_bridge, LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE and sc_ladder_weight on add95e7ade). FAIL: 1 (sc_canal_fire).
  Not counted: 7.
- sc_one_surface: MOD, fixed in the sitting, 1d19197cd4. Red: FAIL on 13d96efe98 (ONE_pond_canal_one_surface_dl 367 dL).
  Green: PASS on 1d19197cd4 and 64fd1f6230. Offline: new C# case Pond_bed_return_leaves_a_pond_with_water_to_the_kernel red
  on the parent return leg (pond 5198 dL), green on the fix; 464e69c624's band removal and its tests back; kernel oracle
  3000/3000; twin selftests green. Item RIMMANDRAKE_SETTLE_FLOWWORKS_SMALL_POND_ON_LONG_CANAL_LIVE closed. Fresh reader:
  RIMMANDRAKE_READ_FIX_1D19197CD4_WITH_FRESH_EYES.
- sc_hole_prison: HARNESS, repaired 64fd1f6230 (site_noise.py, shared with extension_proof). Planted (--abort): FAIL; real:
  PASS. Offline selftest red on the parent. Fresh reader RIMMANDRAKE_READ_FIX_64FD1F6230_WITH_FRESH_EYES.
- sc_covered_pit: HARNESS, repaired f4f885e56b. The 22:54 FAIL was a pirate the spikes killed (44 staged falls: 42 held, 2
  dead in the pit, 0 out). Planted pit_no_spikes: red-seen recorded; real: PASS. selftest_pit_cover_corpse red on a planted
  reader. Fresh reader RIMMANDRAKE_READ_FIX_ADD95E7ADE_WITH_FRESH_EYES (covers f4f885e56b and add95e7ade).
- sc_slime: HARNESS, repaired add95e7ade. Its red-seen with slime_is_water stayed green (two random walkers, 1458 vs 1195
  ticks); now scaled by each colonist's MoveSpeed: planted FAIL (1189 vs 1133), real PASS (8059 vs 1058).
- sc_dig_finds: red-seen re-recorded (dig_finds_nothing) on the current extensions.py.
- sc_canal_fire: FAIL, same cause as before (Pyrelands' Patch_FilthMaker_NoAshOnAsh: spent run not ashed), filed
  RIMMANDRAKE_KEEP_VANILLA_ASH_OFF_ONLY_PYRELANDS_GROUND; FlowWorks' burn-back itself reads right.
- sc_ladder_weight: PASS (scene.py accept --game ArchBig, counts_for_bar True, no stamps; fixture save copied from
  ArchSmall's Saves); --plant limit_low: MOD FAILURE.
- sc_tank_port_first_hose: SUCCESS but counts for no bar: the scene stages its hoses and batteries with s.raw
  (HoseProbe.Now, battery_set), so every run is EXPLORED. --plant second_hose_uncoupled: MOD FAILURE. HARNESS, not repaired
  this session (owed below: stage once into a fixture save, as sc_ladder_weight does).
- sc_hung_bridge run 1 (UNRESOLVED, 0d9afb2923) classed APPARATUS FAULT: it ran on the map sc_pit_crowd left; two fresh-site
  runs read hurt 1.
- sc_moat_walkers 19:49 and sc_slime 23:46: APPARATUS FAULT (WSL could not start python.exe; the bridge client's
  unknown-outcome refusal). run_row.py now reads a WSL launch failure as UNMEASURED (94079e9058).
- Not run this session: sc_lake_endless and sc_river (tier fw_gss_sitting, river save), OL_OWNER_LOOK_READS
  (evening_20261113), LCB_LIT_CHEMFUEL_BLAST_THROWS (explosiveknockback_visit), PIT_LOOK_1114_LIVE, WATER_ONE_SURFACE_LIVE (the
  walk save), the two unrun.jsonl items. The labelled walk save is not staged.

## The owed cases

- Blind challenge cycle 5 plants: not played in a game this visit. PF_SHEETFIRE_* (sc_canal_fire): the check stages a channel,
  not a tar sheet, so it would not have seen them [guess ~70%]. PF_SHEET_CALLER_CROP_NEVER_KILLED: no check drowns a crop
  [measured by reading the commands]. PF_SPRINK_* / PF_FAUCET_* (line style): sc_sprinkler_pump and sc_faucet_drink read the
  net and the drink, not the line look [guess ~80%].
- Lane-1 UNSETTLED rows: settled by their scenes' PASS rows above; not settled for the bars of the 8 checks not counted.
- unrun.jsonl: RIMMANDRAKE_SLOW_TAR_FIRE_IT_WENT_UP_IN_A_WHOOSH and RIMMANDRAKE_SHIFT_SUNK_BODY_OFF_THE_EAST_PIT_WALL: NOT RUN.

## Exit
```
ingame_rows: {sc_dig_and_read: pass, sc_dig_finds: pass, sc_fill_front: pass, sc_fill_tiers: pass, sc_one_surface: pass, sc_source_draws: pass, sc_source_refills: pass, sc_lake_endless: unmeasured, sc_canal_fire: fail, sc_slime: pass, sc_pawn_height: pass, sc_pit_reads: pass, sc_covered_pit: pass, sc_ways_out: pass, sc_sluice: pass, sc_hose_look: pass, sc_one_network: pass, sc_trench_cover_pawns: pass, sc_hung_bridge: pass, sc_ice: pass, sc_river: unmeasured, sc_pit_crowd: pass, sc_moat_walkers: pass, sc_hole_prison: pass, sc_toss_flame: pass, sc_islands_walker: pass, sc_walk_reload: pass, sc_walk_switch: pass, sc_walk_second_order: pass, sc_sprinkler_pump: pass, sc_faucet_drink: pass, OL_OWNER_LOOK_READS: unmeasured, sc_geyser_tub: pass, sc_coating_wash: pass, PIT_LOOK_1114_LIVE: unmeasured, WATER_ONE_SURFACE_LIVE: unmeasured, LCB_LIT_CHEMFUEL_BLAST_THROWS: unmeasured, sc_ladder_weight: pass, sc_tank_port_first_hose: unmeasured, LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE: pass}
strange_open: 0
savegame: none yet (not staged this visit)
exit_met: false
```
