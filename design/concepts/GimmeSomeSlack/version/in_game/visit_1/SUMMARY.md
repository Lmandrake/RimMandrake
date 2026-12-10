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

### Continuation 2 (run rm-detached-bench-rimmandrake-drive-gimmesomeslack-in-game-1796906900, ArchSmall), progress
- 04:55 PST: ArchSmall bridge taken (ArchBig held by the Pyrelands visit). Deployed DLL is faba43d998's; the one later GSS
  commit 4b32e0346d touches only the SelfTest project.
- judge contracts committed (13ebe76de3: version/judge_look_scenes.json, sc_wall_lamp_looks and sc_fallen_wire_curve_look;
  sc_look_menu_icons has none: a cell capture does not show the menus). Both scenes staged on ArchSmall (gss_v1_k: wall
  lamps 5 program rows PASS; fallen curve 6 program rows PASS, open-ground worst turn 48.9 deg < 50).
- judge_beside refused to start three times (05:00-05:02 PST): Archmagi over its load line, then no free Claude slots.

- 05:15-06:05 PST, ArchSmall:
  - sc_electrified_liquid_live: the 1-of-8 miss classed SITE (one-row water strip; tips on the dry rows beside it, 16 stagings
    read); scene repaired 1b379d5703 (plant GSS_PLANT_EL=liquidoff FAIL, real 3/3 PASS). Owed red of
    EL1_dead_floor_end_electrifies_nothing taken on a PF_G_DEAD_END_ELECTRIFIES_WATER-only build: FAIL; release DLL restored.
  - FW_open_ground_no_kink read 51.2 deg (50.0 on Steve1): the Python copy of CordShapeAudit.Kinks drifted (chord-stepped
    resample); the mod's instrument reads 47.0 on the same points (SelfTest --kink-file, evidence/). Port repaired
    0be66767af (HARNESS), guard northstar/selftest_gss_fallen_kink_port.py (red on the old port, green on the repair).
  - sc_ignition_wind_sway_live: the scene read only the Ignition binding (HARNESS); repaired 07f640de44 to force Ignition's
    wind with its own fixture and read the lean at bearing 30 / calm / bearing 130: real PASS, GSS_PLANT_IW=swayoff FAIL.
  - sc_removal_consequence PASS on tier bridge (save GSS_REMOVAL_040_20261210; no error names GSS code).
  - live_cord_texture_station1 / live_wall_faces_station1_3: the ArchSmall UNRESOLVED runs had no walk save loaded (bare
    ground in the capture); on the walk save both read SUCCESS on ArchSmall.
  - 15 + 3 UNRESOLVED runs classed (`classed` on each row) from the repairs that followed them.
  - Walk save GSS_040_WALK_REBUILT_20261210_053533 (ArchSmall, 22-mod walk list, 51 stations; new 49-51 from
    review/stations_040.py, c609566e06); early-look save EarlyLook_GimmeSomeSlack_0.4.0 (a copy, with its signs).
  - The three picture looks still wait on judge_beside (no free Claude slot / load line at every try).

- 06:35-07:12 PST: judge_beside retried every ~2 min for 50 min (06:10-07:00): every try STOPPED (Archmagi over its load
  line or no free Claude slot), so sc_wall_lamp_looks, sc_fallen_wire_curve_look and sc_look_menu_icons stay UNMEASURED.
  Fresh read of the run's scene and test code (Codex, sealed in D:\ClaudeWork\scratch\rimmandrake\fresh_reads\07f640de4460...):
  FIX in stations_040.py (station 49's read counted live floor cells map-wide) and TEST GAP in the kink-port guard; the reader
  repaired both (93dcf7c16e). Its station read named the strips north/south: my sign texts had north and south swapped for
  stations 49 and 50 (z grows northward). Signs corrected and the walk save rebuilt: GSS_040_WALK_REBUILT_20261210_070921
  (walk_twins ok, 4/4 station reads PASS on it); the first walk save (053533) is superseded and was never shown. The early-look
  save was re-copied from the new one.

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

### Continuation 3, 07:25-07:50 PST (ArchSmall, walk list, walk build b6b05a36b71's deploy)
- sc_look_menu_icons PASS on the walk build: 3 program rows PASS (150 menu entries); the shot read by the visit driver, who
  made neither the icons nor the menus: four Restyle icons told apart before the label (screenshots/sc_look_menu_icons_040_walkbuild.jpg).
  judge_beside takes map-cell rects only, so a whole-screen capture of a menu has no judge route; the driver's read decides it.
- sc_wall_lamp_looks re-run on the walk build: 5 program rows PASS; the shot UNMEASURED (COULD NOT LOOK): judge_beside STOPPED
  ("pinned machine Archmagi is closed: no free Claude slots"; load 24.5 over the launch line 17.5). Still owed: its judge look.
- P_D2_fresh_builder_same and sc_true_to_grid: rows re-record the 04:12 PST run with the mod fix faba43d998's before/after
  test (PollKeyChecks --pollkey-only: red rc 1 with the fix's CordBuilder.cs hunk reverted, green rc 0). The fix's one fresh
  read (fix_reviews.jsonl) is the steward's, as the brief says.
- Exit reader repaired (pipeline): an evidence string naming several paths joined by ';', or a glob, now shows the site
  (selftest_site_shown_evidence_list.py; 11 rows read "nothing to show it" with every file on disk).
- The walk list: GimmeSomeSlack's small_list.json named the 12-mod GSS walk tier and said FlowWorks was optional ("the 0.2.0
  walk stations hold no FlowWorks item"), false since 0.3.0's pump station (bar cord_enters_pipe_device_at_corner). Its tier is
  now joint__gimmesomeslack_walk__flowworks_list, the list walk_list_030.json named (removed: one record). The walk save above
  stands on that list.
- Repaired checks, 08:00-09:10 PST: every builder-repaired check now holds a sealed passed repaired_check look
  (judge_looks/verdicts.jsonl): sc_electrified_liquid_live @ 1b379d5703, sc_fallen_wire_curve_look @ 0be66767af,
  sc_ignition_wind_sway_live @ 07f640de44, sc_lone_pole_broken_wires + sc_severed_pole_clicks @ 55676d8252,
  sc_wire_jobs_live @ be46e21b96, sc_shock_floor_live @ e9f19c834b. Getting there took three pipeline repairs, each test
  first: judge_beside read repaired rows only from early_rows.jsonl (93d7c76c07); a reading's logs outside the judge's room
  voided the look (5734cb683e); a live look refused any mod whose DEPLOY_HOLD.txt keeps committed files out of the game
  (f0f4fd7106). Fresh read of the changed files (Codex, sealed): no fault in the code, four test gaps, repaired by the
  reader (ea7ab6f6a9).
- sc_shock_floor_live: the repaired_check judge refused be46e21b96. In the six-plant red build an electrified-water zap,
  not the dead floor, turned SF1_unpowered_floor_harmless red. Planted alone, PF_G_DEAD_FLOOR_ZAPS zaps nobody: it leaves the
  unpowered floor in the live set (liveCells, sparks) while the zap path refuses. Repaired (HARNESS, no mod change):
  SF1 counts the shock floors' own zaps (f294df3295), and the unpowered row needs liveCells 0 (e9f19c834b). Planted alone:
  FAIL (liveCells 4); real build: PASS, rc 0 (evidence/sf1_*).
- Judges' polish lines are in version/polish.md. Two were wrong records, fixed (5734cb683e): test_table.json's commands for
  sc_electrified_liquid_live and sc_ignition_wind_sway_live had lost their flags.
- Still owed: the live judge looks of sc_fallen_wire_curve_look (staged on ArchSmall; judge_beside refused at every try
  from 08:56 PST, Archmagi load 18.1 over its line 17.5) and sc_wall_lamp_looks; the fresh reader of mod fix faba43d998
  (fix_reviews.jsonl: the steward's read, by the brief).

### Continuation 5, 11:10-11:30 AM PST (no game driven; the Conductor's note of 10:55 AM PST closes the visit)
- The Conductor's ruling (note of 10:55 AM PST 2026-12-10 on this item; per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM):
  void the refusal of the fallen-wire look, record the wall-lamp look unrepaired with an owner, write this block, release
  ArchSmall and end; run no check again; the fresh read of mod fix faba43d998 is the steward's.
- sc_fallen_wire_curve_look PASS: the Conductor voided LOOK-GimmeSomeSlack-live_game-1-ea744b as a judge mismeasurement
  (control act ct_000912: the refusal read a 0.6-0.7 cell turn off a picture; the drawn points measure about 1.2 cells).
  Its UNRESOLVED row (row 612) now carries class HARNESS and `classed` APPARATUS FAULT; the new row 615 records the run of
  10:08 PST on the same staging: 6 program rows PASS and the fresh judge LOOK-GimmeSomeSlack-live_game-1-c2df10 PASSED
  fallen_wire_curves_onto_ground (sealed 18:08:19Z, judge_looks/verdicts.jsonl). No check ran again.
- sc_wall_lamp_looks UNMEASURED, not counted (class SITE, unrepaired, owner RIMMANDRAKE_JUDGE_GSS_WALL_LAMP_LOOKS_ON_REPAIRED_SCENE,
  filed as an owed act of the Conductor): its 5 program rows PASS on the walk build; the picture part of bar
  wall_lamp_takes_looks is unjudged. The scene and contract repaired at 2d4f0b5a75 were never staged; the owed item holds
  the staging, the fresh look and the fresh reads of 8a408c55c02 and 2d4f0b5a75. The bar reads undecided at this exit.
- The walk save's station 33 (WALL LAMPS IN THE FOUR LOOKS) carries a floating label at (35,81): "33 OPEN: THE PICTURE
  JUDGE COULD NOT JUDGE THE LAMP LOOKS ... YOUR EYE DECIDES", written into the sign sidecar
  D:\ClaudeWork\rimmandrake\instances\b\JawaBenchReviewSigns\GSS_040_WALK_REBUILT_20261210_070921.txt (and the early-look
  save's sidecar), which the JawaBench companion reads back when the save loads. The save file itself is unchanged. Not
  yet seen drawn in a loaded game.
- Left for the steward: the fresh read of mod fix faba43d998 (fix_reviews.jsonl) and the decision on bar
  wall_lamp_takes_looks (the owed item, or his walk's look at station 33).

## Exit

```
ingame_rows: {P_A8_same_frame_dirty_not_dropped: pass, P_B13_hidden_conduit_hookup_not_drawn: pass, P_B1_rope_settle: pass, P_B3_whip_live_ends: pass, P_B3c_spark_rides_whip: pass, P_B4b_sparks_thrown_ticking: pass, P_B4c_spark_intensity_scales_downed: pass, P_B4d_spark_budget_shared_visible_first: pass, P_B5_selection_highlight: pass, P_B6_tangle_lit_strips: pass, P_B6b_strips_dark_when_dead: pass, P_B7_ground_cords_never_sway: pass, P_B8_lod_far_zoom: pass, P_B9_cutscene_guard_idle: pass, P_D1_zero_tick_rereads_same: pass, P_D2_fresh_builder_same: pass, P_GS1_keep_wires_on_gravship_off_aboard_span_taken_down: pass, P_GS1_keep_wires_on_gravship_on_aboard_span_flies: pass, P_GS2_prelaunch_cords_fail_on_landed_map: pass, P_GS3_auto_link_on_keep_wires_off_span_stays_down: pass, P_M10_tangle_threshold_setting: pass, P_M11_dive_through_setting: pass, P_M12a_slide_under_off_plug_on_cell_centre: pass, P_M12b_slide_under_on_plug_off_centre: pass, P_M13a_linked_one_net_across_gap: pass, P_M13b_far_consumer_powered: pass, P_M13c_unlink_two_nets_relink_one: pass, P_M13d_refusals: pass, P_M13e_hostile_mast_not_autolinked: pass, P_M14_gap_control_without_fix: pass, P_M14a_remove_middle_both_ends_resolve: pass, P_M14b_dead_pole_drops_live_and_dead_cords: pass, P_M14c_live_tip_glows: pass, P_M15_explosion_cuts_span: pass, P_M15a_wire_down_alert_lists_cut: pass, P_M15b_restring_rejoins: pass, P_M15c_wire_down_alert_clears_on_restring: pass, P_M15d_diagonal_cut_halves_meet_on_line: pass, P_M15e_restring_is_a_colonist_job: pass, P_M15f_restring_joined_run_one_look: pass, P_M17_owner_change_cuts_cross_owner_wires: pass, P_M19_tap_drains_one_way: pass, P_M19m_tap_mixed_net_connects_own_conduit: pass, P_M19n_taps_off_control: pass, P_M1_conduit_transparent: pass, P_M1_cords_exist: pass, P_M1_node_census: pass, P_M1c_end_pieces: pass, P_M1e_machine_on_inwall_run_draws_a_cord: pass, P_M1f_machine_on_hidden_conduit_draws_none: pass, P_M1h_cords_drawn_into_holes: pass, P_M20a_fallen_wire_shock_flip: pass, P_M20b_fallen_wire_knockback_flip: pass, P_M20c_fallen_wire_ignites_flip: pass, P_M20d_keep_wires_setting_roundtrip: pass, P_M20e_shock_cells_die_with_wire: pass, P_M21a_cut_wires_on_owner_change_off_keeps_link: pass, P_M21b_cut_wires_on_owner_change_on_cuts_link: pass, P_M21c_drip_loops_off_plain_curve: pass, P_M21d_drip_loops_on_loop_samples: pass, P_M21e_keep_wires_on_gravship_off_setting_state: pass, P_M21f_keep_wires_on_gravship_on_setting_state: pass, P_M22a_kinetic_sway_on_swings_never_cuts: pass, P_M22b_kinetic_sway_off_does_nothing: pass, P_M2_cords_only_within_net: pass, P_M2b_no_vertex_unwalkable: pass, P_M2c_no_sharp_bends: pass, P_M5_local_invalidation: pass, P_M6_overlay_lines_intact: pass, P_M7_off_restores_vanilla: pass, P_M7b_on_again_invisible: pass, P_M8_break_two_ends_live_dead: pass, P_M8c_source_off_reads_dead_250: pass, P_MX_A04_N3_R12_fallen: pass, P_MX_A05_N3_R19_up: pass, P_MX_A06_N5_R6_fallen: pass, P_MX_A07_N5_R12_up: pass, P_MX_A08_N5_R19_cut: pass, P_MX_A09_N2_R6_cut: pass, P_MX_A10_N2_R12_fallen: pass, P_MX_A11_N2_R19_up: pass, P_MX_A12_N3_R6_fallen: pass, P_MX_C00_empty: pass, P_MX_D00_n1_S0: pass, P_MX_D05_n10_S1: pass, P_MX_D10_n100_S2: pass, P_MX_D15_n1000_S3: pass, P_MX_F00_T0_S0: pass, P_MX_F04_T1_S0: pass, P_MX_F11_T2_S3: pass, P_MX_F13_T3_S1: pass, P_MX_F18_T4_S2: pass, P_MX_F21_T5_S1: pass, P_MX_F25_T6_S1: pass, P_MX_F30_T7_S2: pass, P_MX_F33_T8_S1: pass, P_MX_F39_T9_S3: pass, P_MX_F42_T10_S2: pass, P_MX_F47_T11_S3: pass, P_MX_F51_T12_S3: pass, P_MX_F54_T13_S2: pass, P_MX_F56_T14_S0: pass, P_MX_F60_T15_S0: pass, P_P1B_perf_rebuild: pass, P_PT_daily_call_removed_costs_nothing: pass, P_PT_daily_call_seen_costs_goodwill: pass, P_PT_daily_call_unseen_costs_nothing: pass, P_R1_span_altitude_above_pawns_below_blueprints: pass, P_R2_spans_and_heads_drawn: pass, P_R3_sway_proxy: pass, P_R3b_sway_looks_each_draw: pass, P_S10_legacy_default_materials: pass, P_S11_lamp_master_off_vanilla: pass, P_S12a_D1_legacy_run_one_look: pass, P_S12b_D7_bulk_spawn_cost: pass, P_S12c_D5_multilink_one_frame: pass, P_S12d_D4_pending_queue_save: pass, P_S12e_batched_links_merge: pass, P_S1_pick_reaches_blueprint: pass, P_S2_blueprint_frame_building: pass, P_S3_god_mode: pass, P_S4_copy_carries_look: pass, P_S5_reinstall_keeps_look: pass, P_S6_spans_in_pole_look: pass, P_S7_save_load_styles: pass, P_S8_legacy_unstyled_draws_default: pass, P_S8b_legacy_joined_to_styled_stores_look: pass, P_S9a_two_runs_two_styles: pass, P_S9b_bridge_largest_wins: pass, P_S9c_split_keeps_styles: pass, P_S9d_restyle_and_materials: pass, P_SC_bend_draws_no_joint_tee_draws_one: pass, P_SC_box_stub_slope: pass, P_SC_cord_end_one_kind: pass, P_SC_cords_all_slack: pass, P_SC_cut_battery_each_side_both_live: pass, P_SC_cut_never_powered_both_dead: pass, P_SC_dead_wire_lights_no_fuel: pass, P_SC_dead_wire_shocks_nobody: pass, P_SC_doorway_run_is_one_cord: pass, P_SC_floor_end_bites_aerial_master_off: pass, P_SC_floor_end_cord_behind_spares: pass, P_SC_floor_end_dead_spares: pass, P_SC_floor_end_every_end_over_spark_budget: pass, P_SC_floor_end_fixer_spared_other_builder_shocked: pass, P_SC_floor_end_live_shocks: pass, P_SC_floor_end_unfinished_run_bites: pass, P_SC_no_two_cords_alike: pass, P_SC_restring_drafted_no_job: pass, P_SC_restring_work_scheduler_takes_it: pass, P_SC_shock_reach_deck_cord_per_value: pass, P_SC_shock_reach_default_all: pass, P_SC_shock_reach_three_values: pass, P_SC_shock_switch_default_on: pass, P_SC_shock_switch_off_keeps_reach: pass, P_SC_sparse_room_no_tangle: pass, P_SC_splicer_spared_bystander_shocked: pass, P_SC_statics_clear_between_games: pass, P_SC_under_battery_dry: pass, P_SC_under_furniture_dry: pass, P_SC_under_item_stack_dry: pass, P_SC_under_junction_piece_dry: pass, P_SC_under_liquid_pit: pass, P_SL1_save_landed_new_file_only: pass, P_SL2_save_names_no_class_of_ours: pass, P_SL3_after_load_census_equal: pass, P_ST1_styles_textures_load: pass, P_ST2_switch_changes_textures: pass, P_ST3_extcord_colour_modes: pass, P_ST4_settings_roundtrip: pass, P_ST5_restore_default_and_master: pass, P_SW1_highlight_off_draws_no_ring: pass, P_SW2_lod_off_far_zoom_draws_full: pass, P_SW3_break_readout_off_no_glow_no_whip: pass, P_SW4_sparks_only_overlay_shut_no_glow: pass, P_SW5_hide_hookup_off_leaves_vanilla_wire: pass, P_SW6_needless_loops_off_reaches_builder: pass, P_WD_reload_live_dead_ends_equal: pass, P_WD_reload_true_to_grid: pass, P_WD_save_before_cut_refused: pass, P_Z_log_budget: pass, live_cord_texture_station1: pass, live_wall_faces_station1_3: pass, sc_battery_takes_looks: pass, sc_conduit_invisible: pass, sc_cord_entry_pump: pass, sc_cords_slack: pass, sc_cords_under_items: pass, sc_cut_ends: pass, sc_dense_tangle: pass, sc_electrified_liquid_live: pass, sc_every_switch_off: pass, sc_fallen_span: pass, sc_fallen_wire_curve_look: pass, sc_floor_end_shock: pass, sc_four_looks: pass, sc_fuel_ignition: pass, sc_gravship: pass, sc_ignition_wind_sway_live: pass, sc_junction_strips: pass, sc_launch_warns_snapping_wires: pass, sc_lone_pole_broken_wires: pass, sc_look_menu_icons: pass, sc_no_repeat: pass, sc_no_roof_over_pole: pass, sc_no_sharp_turn: pass, sc_owner_change: pass, sc_pole_icons_loaded: pass, sc_pole_south_of_tree: pass, sc_rejoin_clears_cut_wire: pass, sc_removal_consequence: pass, sc_restring: pass, sc_restyle_whole_line: pass, sc_rewire_cost: pass, sc_save_reload_wire_down: pass, sc_settings: pass, sc_severed_pole_clicks: pass, sc_ship_ground_wire_snaps: pass, sc_shock: pass, sc_shock_floor_live: pass, sc_shock_reach: pass, sc_shock_restring: pass, sc_spans: pass, sc_statics_new_game: pass, sc_stub_joins: pass, sc_switch_light: pass, sc_switch_off_ends: pass, sc_tap_theft: pass, sc_true_to_grid: pass, sc_wall_lamp_looks: unmeasured, sc_walls: pass, sc_wire_jobs_live: pass, sc_zap_bodies_live: pass, sc_zero_four_switches_live: pass}
strange_open: 0
savegame: D:\ClaudeWork\rimmandrake\instances\b\Saves\GSS_040_WALK_REBUILT_20261210_070921.rws
exit_met: false
```
