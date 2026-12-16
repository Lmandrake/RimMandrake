# WB-cause-RIMMANDRAKE-FIX-IGNITION-WALK-LOOK-FAULTS-BEFORE-RUN-TWELVE-20261216-225637 (cause:RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_TWELVE)

Unit: rm-detached-bench-rimmandrake-calibrate-walk-look-judge-pe-1797461814, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_PEBBLES_AND_WATER | REAL | closed | d5ba8304a8 (brief + case + boundary page) | none: the brief is read by the next Ignition walk look (run twelve) |

Group 1 (one cause): Ignition arrival 1 run eleven faulted unmodified vanilla rendering at stations 7 and 10 (cell-wide,
soft-edged DebrisStoneA/B scatter pebbles on clear Soil) and station 4 (soil beside shallow water looking warmer by
simultaneous contrast; overlapping tiles differ by a mean of 0.08 to 0.62 out of 255). `walk_look.BRIEF` now names both
and keeps a seam or jump inside one picture a fault. The new case
`selftest_walk_look.py::t_the_brief_names_large_pebbles_in_clear_air_and_water_contrast` was red (3 fail) before the
edit and green after it; the whole selftest_walk_look passes (0 fail).
Fresh read of d5ba8304a8: selftest_walk_look.py PASS (Gemini); walk_look.py is FLAGGED (older) and owes no read.

Context after group 1: 99549 tokens (GO ON).
Evidence: /mnt/d/ClaudeWork/rimmandrake/calib_pebbles_selftest_walk_look.log, /mnt/d/ClaudeWork/rimmandrake/calib_publish.log.
