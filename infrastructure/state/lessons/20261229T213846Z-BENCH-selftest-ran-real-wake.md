A selftest that calls handoff.wake() or seat_restart.cmd_wake runs the real wake. On 2026-12-29 selftest_account_stop_notice.py wrote itself into the live restart/BENCH.killed.json as the window that had read the Conductor's restart. Set RM_DISPATCHER_STATE and RM_CONDUCTOR_LOG to a temporary folder first; seat_restart._write_json now refuses a test that writes the live folder.
item: RIMMANDRAKE_HOLD_SEAT_RESTART_WHILE_HE_HAS_UNSENT_TEXT
home: src/RimMandrake/rimflow/test_process.py
