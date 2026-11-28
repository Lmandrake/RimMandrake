A systemd unit's ExecCondition runs before its ExecStart. So a start check that runs code from a clone that ExecStart syncs runs the stale code, and a refused unit never reaches the sync: the clone refuses its own runs for good. Run a start check from the code that admitted the run (the launcher's), with the run's clone only as a fallback.
item: RIMMANDRAKE_FIX_ROLE_START_CHECK_RUNS_STALE_CLONE_CODE
home: design/specs/2026-11-18-pipeline-control-surface/boundary.md
