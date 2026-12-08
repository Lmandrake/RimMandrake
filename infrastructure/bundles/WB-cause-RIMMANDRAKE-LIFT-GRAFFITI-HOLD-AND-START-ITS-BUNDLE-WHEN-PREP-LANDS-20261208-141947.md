# WB-cause-RIMMANDRAKE-LIFT-GRAFFITI-HOLD-AND-START-ITS-BUNDLE-WHEN-PREP-LANDS-20261208-141947

State: done. 2 members, 2 closed.

- `RIMMANDRAKE_READ_COLONISTS_ON_MAIN_THREAD_SITE_HOLD_VOIDS`: REAL. RimWorld 1.7 MapPawns.AssertMainThread refuses
  rimworld/list_colonists currentMapOnly=False. Fixed at 201cbcdbd23c: companion tool jawa/colonists_every_map (main
  thread) and helpers.colonists_every_map, used by disease_traits_off, validity._colony_elsewhere, Pyrelands
  northstar_site._colonists and Pyrelands validation._offsite. Selftests red on the parent, green on the fix. Fresh
  read repairs at 938563f4874. Live: prove_colonists_every_map.py GREEN on ArchSmall 1.7.5028 (4 colonists on 2 maps,
  Sickly removed from the colonist on the map that was not current). The fresh read of the two Pyrelands files is
  owed: fresh_reader.py refuses them while Pyrelands is OFF by pipe.
- `RIMMANDRAKE_FIX_STEVE_TWO_SCREENSHOT_NEVER_WRITTEN_ON_WAYLITH`: REAL, and the ticket's claim was partly wrong
  (Steve1 failed the same way; Steve2 wrote captures on 2026-12-07 08:11). Cause read from the decompiled engine host
  of RimWorld 1.7 (Waylith.dll and Waylith.Windowing.dll in the game folder): a game window that does not present
  renders no frame, so RimWorld writes no screenshot. The display-off case already has its guard
  (RIMMANDRAKE_TRACE_ARCHBIG_STOPS_DRAWING_FRAMES_BRIDGE_STILL_ANSWERS, 0b5fad80d70). This run: rimbridge_client names
  jawa/render_state's reading on every screenshot timeout (0f4e021e6dfb); build.py refuses duplicate [Tool] names
  (9367069d841c), after a duplicate of this run broke the companion's registration on ArchSmall; two selftests already
  red on origin repaired. Live: prove_render_state.py GREEN both ways on ArchSmall. Fresh read repairs at b4e0ccb2e06.

Next: nothing in this bundle.
