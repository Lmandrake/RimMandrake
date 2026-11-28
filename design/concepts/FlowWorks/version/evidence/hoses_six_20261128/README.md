# RIMMANDRAKE_MEND_FLOWWORKS_HOSES_SIX_OLD_FAULTS_ONE_SYSTEM: live evidence, ArchSmall, 2026-11-28

- `od1_old_build_archsmall.json`: `validation_hose.py --overdraw` on the build before the fix. OD1 FAIL: sandbags built
  under a laid hose that cannot re-route, read paused at once: 20 of 20 strand samples drawn UNDER them. OD1b (300 ticks
  later, after the corridor recheck re-laid the hose) PASS.
- `od1_fixed_build_archsmall.json`: the same scene on the fixed build: OD1 and OD1b PASS.
- `proof_hose_hose_maze_relay_walls_fixed_build.json`: `proof_hose.py --live --only hose,maze,relay,walls` on the fixed
  build: 26 of 26 PASS (H6 reads plump 23.6669 against flat 23.6668: equal length by the G2 rule).
- `station83_*`: walk map station 83 staged alone (`walk_map.row_hose`). Old facing (North): pathLen 14.69, bbox up to 4.6
  squares north of the line. New facing (toward the tank): pathLen 8.55, straight. Both read Flat: the pump moved nothing
  in 2,500 ticks (filed apart).
