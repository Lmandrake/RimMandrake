# WB-cause-RIMMANDRAKE-FIX-IGNITION-WALK-LOOK-FAULTS-BEFORE-RUN-SEVEN-20261214-191004

State: done. 1 member, 1 fixed.

- `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_PEBBLES_UNDER_GRASS`: REAL. Test first: new check
  `the_brief_names_pebbles_partly_under_grass` in src/RimMandrake/rimflow/selftest_walk_look.py, seen FAIL before the
  fix. Fixed at 5e54b77efff7 (the walk look judge prompt in src/RimMandrake/rimflow/walk_look.py names a vanilla scatter
  pebble partly under grass, with only a faint rounded rim showing, as ordinary RimWorld art; boundary page
  design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md extended). Fresh read sealed; its one TEST GAP (crop
  pixels) repaired by the reader at d20724d669.

Next: nothing in this bundle.
