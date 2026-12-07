# FlowWorks 0.2.0, in-game visit 1 (run two)

Driver: rm-detached-bench-rimmandrake-drive-flowworks-in-game-visit-one-run-two (item RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_ONE_RUN_TWO), ArchBig on Archmagi.

## Progress

- 2026-12-06 23:58 PST: bridge on ArchBig taken. rows.jsonl held 102 test-lane rows from Steve1/Steve2 (21 checks PASS; most others COULD NOT LOOK: bridge tools refused there, or a Unity MissingMethodException). 42 checks to run here (sc_raid_finds_its_way paused: no row).
- 00:02 PST: ModsConfig held Graffiti's 12-mod list; `modset_builder.py --tier flowworks_list --apply --by BENCH` wrote 22 mods; ArchBig relaunched. Game build 1.7.5028 rev893. FlowWorks deployed = 2ad111233c (game-repair: nothing to deploy). Rows go through run_row.py -> `maturation.py visit-row`.
- 00:05-00:35 PST, the pass on flowworks_list (ArchBig), one row each [measured]:
  - PASS: sc_one_network, sc_pour_spreads, sc_dig_and_read, sc_dig_finds, sc_fill_tiers, sc_slime, sc_pit_reads, sc_covered_pit, sc_sluice, sc_ways_out, sc_pit_crowd, sc_hung_bridge, sc_canal_fire, sc_tar_sheet_fire (14).
  - FAIL, to diagnose after the pass: sc_source_refills, sc_walk_reload, sc_walk_switch, sc_pipe_down_pit_wall, sc_pool_intake_lift, sc_wet_sluice_face, LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE (water 5.737 of 6.0 m, north 1.439 of 1.5: theory, the new canal film debits the canal).
  - UNMEASURED, harness suspected (0.2.0 scenes were only run on fake bridges): sc_canal_film_crops (ProofSheetLedger called with '': static_call finds no 0-param method), sc_every_switch_off (same), sc_pump_station_gain, sc_two_liquids_one_network, sc_network_panel, sc_tank_gauges, sc_rain_fills_moat (Steve: "companion refuses undeclared arguments"), sc_fountain_liquids, sc_swale_soaks, sc_works_rebuild_turn, sc_pit_depth_look, sc_hidden_body_sign, sc_steel_span_pawn (Steve: destroy_batch never removes pawns).
  - sc_ladder_weight, sc_tank_port_first_hose: rows read FAIL but never reached the game (APPARATUS: under python.exe, git refused a too-long command line, WinError 206; under WSL python the bridge is unreachable). To be classed and the runner repaired.
  - Not run yet: WATER_ONE_SURFACE_LIVE (walk save), OL_OWNER_LOOK_READS and PIT_LOOK_1114_LIVE (tier evening_20261113), LCB_LIT_CHEMFUEL_BLAST_THROWS (tier explosiveknockback_visit), sc_river (fw_gss_sitting; rerun_relation may carry it). sc_raid_finds_its_way: paused, no row.
