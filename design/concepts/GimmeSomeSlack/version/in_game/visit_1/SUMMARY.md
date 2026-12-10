# GimmeSomeSlack 0.4.0, in-game visit 1 (driver run RIMMANDRAKE_DRIVE_GIMMESOMESLACK_IN_GAME_VISIT_ONE_RUN_FOUR)

Status: IN PROGRESS (skeleton written 2026-12-10 before the first live call).

## Start state
- rows.jsonl held 301 rows from the test lane (Steve1, Steve2; 2026-12-06 to 2026-12-09): 196 checks PASS on their last row,
  6 FAIL (outcome UNRESOLVED), 9 COULD NOT LOOK; 23 stage-6 checks had no row (no testq block: they run here).
- Mod source since the rows' build 7f4fe98be3: one change, RM_ShockFloor.xml (drag field drawStyleCategory Floors, 4d41f53bff).
- This run: ArchSmall, tier gimmesomeslack (small list), the 38 checks above.

## Progress
- 01:15 PST ArchSmall up on tier gimmesomeslack (12 mods); game-repair: the deployed copy matches the repo (ad2f1e739f).
- Lane worker run here on the 16 takeable checks (scratch gss_v1_a): same readings as Steve1. sc_statics_new_game PASS.
- Found (classing after the pass): (a) prove_gravship.py starts a fresh quicktest and never calms it; the map has an
  insect infestation, no colonist reaches the pad, and every later site is refused for hostiles (HARNESS/SITE, both games);
  (b) M21c/M21d: every strand sample reads ok, the rule verts == 2 x points misses by a constant 126 points on both settings
  (suspect: the span-end insulators added to the span mesh); (c) S12e: one look after the merge, two run ids;
  (d) D2_fresh_builder_same read FAIL once in the second proof run (1 missing, 1 extra edge on F51_T12_S3), PASS in the first.
- Running proof_all with its offline gate (the scenes need rows O1-O8) for the 7 scene checks that read them.
- 02:00 PST: 35 rows written for this run (visit-row, identity tier gimmesomeslack, mod_sha 32cd5261eea, game build 1.7.5028).

## Continuation 1 (run rm-detached-bench-rimmandrake-drive-gimmesomeslack-in-game-1796897629, ArchSmall)
- 02:20 PST: the previous run's orphan bundle held only a ledger line already on origin; nothing restored.
- Harness/site repairs (no mod file changed), each read red on a plant and green on the real build:
  - P_M21c/P_M21d (HARNESS, 23fc635d31): the vertex rule predated the UV cut (5d1919f666); ribbon_verts_ok counts the cut
    stations. Red: the live span reading with the cut removed (selftest); green: proof gss_v1_g.
  - P_S12c/P_S12e (SITE, 3fffd90bb5): 'Auto-link selected' links by hand and 0.4.0's wireWorkIsJob left the spans Planned;
    the scenes link with instant wire work. Red: GSS_PLANT_S12=split (style_plant.json); green: style_real.json.
  - sc_zap_bodies_live (SITE, 284645e82c + 3fffd90bb5): bodies cross a live fallen wire, a weak-heart colonist is staged,
    healthy bodies are healed first (2 of 60 spawned colonists carry HeartArteryBlockage, measured), each pawn's own zap is
    declared to the clock governor. Red: GSS_PLANT_ZAP=shockoff; green: zap-bodies-real.json.
  - Fresh read of the three (Codex, 3fffd90bb5): TEST GAP in the M21 selftest and FIX in S12e (both planned spans must be
    Up); the reader repaired both (c89fb3bee8). Proof gss_v1_h on tier gimmesomeslack_flowworks: 178/179 PASS (S12e,
    SC_under_liquid_pit, SC_shock_reach_deck_cord_per_value PASS), D2 FAIL on F51_T12_S3 again.
- D2 hunt: the fresh and running keys differ only in the end's live letter (fresh L, running D): a stale piece, not an
  order-dependent lay. The hunt run rm-detached-bench-rimmandrake-hunt-cord-builder-fresh-diff-1796897973 landed the mod
  fix faba43d998 (the poll watches every cell a key reads) at 03:04 PST. build_match then names all 234 checks: the whole
  visit reruns on the fixed build. 03:33 PST: fixed DLL deployed on ArchSmall (tier gimmesomeslack_flowworks), full proof
  running (gss_v1_i); then the ~29 one-off scripts.
- The test lane's visit feed refuses GimmeSomeSlack now (host facts: mods absent on SteveDesktop for the Ignition check).

### Continuation 1, state at 04:45 PST (fixed build faba43d998, ArchSmall, tier gimmesomeslack_flowworks)
- 227 of 234 stage-6 checks PASS on the fixed build (rows of unit ...-1796897629 after 03:30 PST). D2_fresh_builder_same PASS:
  the hunt's fix holds on the reading that failed 2 of 3 times before it.
- Scene repairs this run (no mod file changed; each red on a plant or the old staging, green on release): M21 vertex rule
  (23fc635d31), S12c/S12e instant wire work (3fffd90bb5; reader repair c89fb3bee8), ZB1 restaged (284645e82c, 3fffd90bb5,
  55676d8252), wire-click scenes instant wire work (55676d8252), SF1/ZB1/EL1 park colonists (be46e21b96).
- Blind cycle 1 plants, measured on one combined planted build (gss_v1_p): PF_G_PLAYER_LINK_INSTANT and
  PF_G_RETRACT_LEAVES_FAR_HALF seen by WJ1 (Steve2, 2026-12-06); PF_G_DRY_GROUND_CONDUCTS seen by EL1_fuel_control;
  PF_G_DEAD_FLOOR_ZAPS and PF_G_CUT_SPAN_UNLINK_ORDERED unseen by the old rows, now seen by the new rows
  SF1_unpowered_floor_harmless and WJ1_cut_span_unlink_takes_it_down (be46e21b96); PF_G_DEAD_END_ELECTRIFIES_WATER: new rows
  EL1_dead_floor_end_electrifies_nothing / EL1_floor_end_turned_live_electrifies PASS on release, their red is OWED (the red
  taken was on an earlier staging where DRY_GROUND also acted); PF_K_LAUNCH_NAMES_CUT and PF_G_DIALOG_IGNORES_WARN_SWITCH change
  nothing the game shows (masked by AerialMath.PlanRemoval's SpanIsPhysicallyUp and AerialMath.LaunchWarning's warn argument).
- build_state.md re-read against faba43d998 (cb56350814): mod_built BUILT.
- Not done (in order): (1) the three picture looks (sc_wall_lamp_looks, sc_look_menu_icons, sc_fallen_wire_curve_look): write
  version/judge_look_scenes.json (capture rects per scene) and run judge_beside.py look live_game; (2) live_cord_texture_station1
  and live_wall_faces_station1_3 UNRESOLVED on ArchSmall: run on ArchBig on this build; (3) sc_electrified_liquid_live: class
  the el6 run (liquid count 0 ten ticks after the cut, 1 of 8 runs) and take the DEAD_END-only planted red; (4)
  sc_removal_consequence (tier bridge) and sc_ignition_wind_sway_live (joint GimmeSomeSlack+Ignition list); (5) the walk
  savegame, the early-look save, the Exit block.

## What ran here and what it read (ArchSmall, tier gimmesomeslack, scratch /mnt/d/ClaudeWork/scratch/gss_v1_*)
- PASS (20): sc_statics_new_game; sc_conduit_invisible, sc_cords_slack, sc_save_reload_wire_down (proof with its offline
  gate, gss_v1_c); the gravship set after the staging repair: P_GS1 on/off, P_GS2, P_GS3, sc_ship_ground_wire_snaps (GS4),
  sc_launch_warns_snapping_wires (GS5), sc_gravship; sc_every_switch_off (ST5); sc_zero_four_switches_live (ST6);
  sc_rejoin_clears_cut_wire (station 48); sc_battery_takes_looks (station 34); live_wall_faces_station1_3;
  sc_look_menu_icons, sc_pole_south_of_tree, sc_wall_lamp_looks, sc_fallen_wire_curve_look (program rows PASS, shots read
  by the visit driver); sc_shock_floor_live (after the spawn repair).
- Repaired checks (HARNESS/SITE, no mod change):
  - bridgetools/prove_gravship.py: (1) calm the fresh quicktest (insects); (2) order colonists onto the pad in 2000-tick
    steps (one 5000-tick order outran the bridge's 60 s operation limit: 0 aboard). Known-bad reading FAIL
    (gss_v1_b run_03, gss_v1_d first pass), real build PASS (gss_v1_d second pass).
  - validation_aerial.py SF1/ZB1: jawa/spawn_pawn kind= -> kindDef= (refused by the companion, no pawn, row read MOD FAIL);
    a refused spawn reads UNMEASURED/HARNESS. Known-bad FAIL gss_v1_b run_01, real PASS gss_v1_f.
- Open lines (rows written, classed where the evidence allows):
  - P_M21c/P_M21d FAIL, class HARNESS: samples all right, the vertex rule misses by a constant 252 vertices on both settings
    (span mesh holds more than the strand ribbons; suspect span-end insulators e31e3374f4). Repair drip_verdict; plant; rerun.
  - P_S12e FAIL, UNRESOLVED: one look after the merge, two run ids. Read whether the row's one-run demand is the bar.
  - P_S12c UNMEASURED HARNESS (scene does not stage two looks) -> sc_rewire_cost UNMEASURED.
  - P_D2_fresh_builder_same FAIL MOD (2 of 3 ArchSmall runs; hunt opened) -> sc_true_to_grid FAIL.
  - sc_spans, sc_four_looks, sc_settings FAIL only through M21c/M21d and S12e.
  - sc_zap_bodies_live FAIL SITE: the player's pawns cross the shock floor, which spares the player's own; the scene must
    cross a live fallen wire; the weak-heart colonist the bar names is not staged.
  - sc_lone_pole_broken_wires (wire_click_new) and sc_severed_pole_clicks (wire_click_restore) FAIL, not yet classed.
  - live_cord_texture_station1 FAIL (0 band pixels on ArchSmall), not yet classed (ArchSmall graphics vs regression).
- Not yet run: sc_stub_joins (owner look save GSS_OWNER_LOOK_20261116), sc_cord_entry_pump (tier gimmesomeslack_flowworks),
  sc_ignition_wind_sway_live (joint Ignition list), sc_removal_consequence (tier bridge, a save from the mod's tier).
- Owed blind-challenge plants: PF_G_DEAD_FLOOR_ZAPS for sc_shock_floor_live not planted live (SF1_dead_floor_harmless compares
  zaps across a dead crossing, would see it [guess ~85%]); the wire-jobs and electrified-liquid plants: their checks PASS on
  Steve1, plants not run live in this run.
- Walk savegame, early-look save and the Exit block: not written yet.
