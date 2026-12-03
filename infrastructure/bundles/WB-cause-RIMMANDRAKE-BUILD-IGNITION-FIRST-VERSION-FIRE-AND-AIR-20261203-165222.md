# Work bundle WB-cause-RIMMANDRAKE-BUILD-IGNITION-FIRST-VERSION-FIRE-AND-AIR-20261203-165222

Cause: RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR. Seat BENCH. State after group 1 (the only member): done.

## RIMMANDRAKE_FIND_MASK_WEAR_SILENTLY_FAILS_ON_IGNITION_SMALL_LIST: REAL, fixed

- Cause: every test tier loads Cherry Picker with the SHIP cut list (modset_builder.CHERRY). That list cuts
  Apparel_GasMask and Apparel_ClothMask. Cherry Picker 1.6 Patch_Wear (Pawn_ApparelTracker.Wear) skips the Wear of a cut
  apparel with no log line. Ignition does not touch apparel.
- 7939e400: sc_breathing stages Apparel_VacsuitHelmet (kept; immuneToToxGasExposure) with a 600-tick wear wait;
  selftest_ignition_scenes refuses a Wear order on a cut apparel (red on the old staging; red-seen T_SCENE_DECISIONS).
- 6414298a: a second fault on the path. Since 1fade91e, every scene accept from a WSL clone was refused
  SCRIPT_NOT_IN_REPO, because zsh globbed the `:(top,literal)` pathspec through wsl.exe (Ignition batch b10: 6 of 6).
  scene_world now calls `wsl.exe --exec`.
- c1451456: s.act.job refuses a Wear of a SHIP-cut apparel (CUT_APPAREL), so that no mod repeats the trap.
- Fresh reads: 7939e400 (reader repair f22319c7, sc_breathing comparison timing), 6414298a (test gap 30353f14),
  c1451456 (indexed alias fix c93bdfe2).
- Live (ArchBig, Ignition tier): wear probe `/mnt/d/ClaudeWork/scratch/mask_wear_probe/wear_probe.log`; sc_breathing at
  281eb3c4: staged_gear, mask_window and goggles_not_mask PASS. The verdict is COULD NOT LOOK (alias g has an unproved
  link). The retreat rows, warn_before_collapse_gas, staged_refuges and worker_avoids stay open on the parent build.
