# WB-cause-RIMMANDRAKE-FIX-IGNITION-WALK-LOOK-FAULTS-BEFORE-RUN-FOUR-20261214-153844

- Unit: the walk_look judge brief (src/RimMandrake/rimflow/walk_look.py), cause RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_FOUR.
- Member RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_FAULTS_RUN_FOUR: REAL; done. Landed f625d8bb69; closed f13ce8c79f.
- Test: selftest_walk_look.py t_the_brief_names_run_four_base_game_looks, red before (2 fail), green after.
- Fresh read sealed for f625d8bb69. The reader repaired a route-retry test gap in selftest_walk_look.py at 3e52261e37.
- Restarts: 0. Open members: none.
