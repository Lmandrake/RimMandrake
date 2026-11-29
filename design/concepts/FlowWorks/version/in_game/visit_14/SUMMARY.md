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

## What ran, what failed, what was done

- Deployed and loaded: FlowWorks 0d9afb2923 (the sluice fix), ArchBig, tier flowworks_list (21 mods, all five DLC). Five rows
  (sc_dig_and_read, sc_dig_finds, sc_fill_tiers, sc_slime, sc_covered_pit) ran on dabe3e0b12, before the fix; the fix touches
  only RM_FlowDoorRules.SealPanel (a shut sluice), which none of those five stages.
- PASS [measured]: 29. FAIL [measured]: 1 (sc_canal_fire). Not counted: 10.
- sc_sluice: MOD, fixed in the sitting: 0d9afb2923. Red: flow_doors FAIL twice on dabe3e0b12 (grate_passes_sluice_seals, water
  12500 dL past a shut sluice). Green: 6/6 on 0d9afb2923. Fresh reader: RIMMANDRAKE_READ_FIX_0D9AFB2923_WITH_FRESH_EYES.
- sc_pit_reads: HARNESS, repaired: efa489d878 (extension_proof SITE_NOISE). Planted superdeepCaptureEnabled off: FAIL 0/3;
  real build: PASS 7/7. Offline selftest red then green. Fresh reader: RIMMANDRAKE_READ_FIX_EFA489D878_WITH_FRESH_EYES.
- sc_canal_fire: MOD FAILURE in Pyrelands, not FlowWorks: no ash on the spent run (ash 0); pyrelandsEnabled off: ash 6, PASS.
  Filed RIMMANDRAKE_KEEP_VANILLA_ASH_OFF_ONLY_PYRELANDS_GROUND (other-mod). The bar canal_fire_burns_back stays undecided.
- sc_hung_bridge: run 1 UNRESOLVED (a rider fell 4 m and read hurt 0, on the map pit_crowd left); the clean run on a fresh calm
  site PASS. The UNRESOLVED run holds the pass until someone classes it.
- sc_tank_port_first_hose: APPARATUS FAULT: the scene (and scene_ladder_weight) hard-codes GAME = "ArchSmall", another run's
  game this visit. Not run here.
- LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE: PASS 3/3 on both builds, but the scene writes no site read-back (site_checked false).
- Not run: sc_lake_endless and sc_river (the river site save is on tier fw_gss_sitting), OL_OWNER_LOOK_READS
  (evening_20261113 tier), LCB_LIT_CHEMFUEL_BLAST_THROWS (explosiveknockback_visit tier), PIT_LOOK_1114_LIVE,
  WATER_ONE_SURFACE_LIVE (the walk save), sc_ladder_weight.

## The owed cases

- Blind challenge cycle 5, the planted faults: none was played in a game this visit. PF_SHEETFIRE_* (sc_canal_fire): the check
  reads the burning front, its reach and the ash on a channel. It stages no tar SHEET, so it would not have seen either
  sheet-fire plant [guess ~70%]. PF_SHEET_CALLER_CROP_NEVER_KILLED: no check of this visit drowns a crop: not seen [measured
  by reading the commands]. PF_SPRINK_* and PF_FAUCET_* (the line style): sc_sprinkler_pump and sc_faucet_drink PASS read the
  net and the drink, not the line look, so they would not have seen them [guess ~80%].
- Lane-1 UNSETTLED rows: settled by their scenes' rows above where those PASS; not settled for the bars of the 11 checks not
  counted.
- The road back (unrun.jsonl): RIMMANDRAKE_SLOW_TAR_FIRE_IT_WENT_UP_IN_A_WHOOSH and RIMMANDRAKE_SHIFT_SUNK_BODY_OFF_THE_EAST_PIT_WALL:
  NOT RUN this visit.

## Exit
```
ingame_rows: {sc_dig_and_read: pass, sc_dig_finds: pass, sc_fill_front: pass, sc_fill_tiers: pass, sc_one_surface: pass, sc_source_draws: pass, sc_source_refills: pass, sc_lake_endless: unmeasured, sc_canal_fire: fail, sc_slime: pass, sc_pawn_height: pass, sc_pit_reads: pass, sc_covered_pit: pass, sc_ways_out: pass, sc_sluice: pass, sc_hose_look: pass, sc_one_network: pass, sc_trench_cover_pawns: pass, sc_hung_bridge: unmeasured, sc_ice: pass, sc_river: unmeasured, sc_pit_crowd: pass, sc_moat_walkers: pass, sc_hole_prison: pass, sc_toss_flame: pass, sc_islands_walker: pass, sc_walk_reload: pass, sc_walk_switch: pass, sc_walk_second_order: pass, sc_sprinkler_pump: pass, sc_faucet_drink: pass, OL_OWNER_LOOK_READS: unmeasured, sc_geyser_tub: pass, sc_coating_wash: pass, PIT_LOOK_1114_LIVE: unmeasured, WATER_ONE_SURFACE_LIVE: unmeasured, LCB_LIT_CHEMFUEL_BLAST_THROWS: unmeasured, sc_ladder_weight: unmeasured, sc_tank_port_first_hose: unmeasured, LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE: unmeasured}
strange_open: 0
savegame: none yet (not staged this visit)
exit_met: false
```
