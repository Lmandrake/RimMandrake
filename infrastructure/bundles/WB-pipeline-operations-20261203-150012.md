# WB-pipeline-operations-20261203-150012 (pipeline:operations): state

| ticket | class | outcome | commit |
|---|---|---|---|
| RIMMANDRAKE_LET_CONDUCTOR_LAUNCH_PAST_ALL_OFF_LANE_LEAKED_TWO | REAL | closed | 60b345100d |
| RIMMANDRAKE_NAME_GAME_LOCK_QUERY_LINE_LIMIT_DANGER_AT_ITS_EDGE | REAL (part already fixed by 9f3ac8ff7d, then undone by d985951031) | closed | 60b345100d |

- Fix: `detached_helper.py launch --despite-off WHY` (the Conductor window or the owner only; run_host forwards it). Control admits
  the launch past a control off of `all` or of the run's family by one `despite_off` act. No switch moves. His holds, the one-mod rule and narrow offs still refuse it.
- Game lock: `_QUERY_LINES` set from the 100 ms wall bound (10,000), plus a check that leaves room for 500 new statements.
- Red and green logs: /mnt/d/ClaudeWork/scratch/despite_off_red/.
- Fresh read: none owed. fresh_reader.py reads all six changed files as FLAGGED (older bytes), and a flagged file gets no third read.
- UNRUN live: a Conductor-window launch while `all` is off (needs the Conductor window).
