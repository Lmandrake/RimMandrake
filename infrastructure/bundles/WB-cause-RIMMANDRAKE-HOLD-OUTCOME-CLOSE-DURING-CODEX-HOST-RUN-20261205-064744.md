# Work bundle WB-cause-RIMMANDRAKE-HOLD-OUTCOME-CLOSE-DURING-CODEX-HOST-RUN-20261205-064744

| ticket | class | outcome | commit |
|---|---|---|---|
| RIMMANDRAKE_REPAIR_TREECHECK_SLOT_TIMING_FALSE_RED_UNDER_LOAD | REAL (a door false red happened: 4.16 s on a correct gate vs a 2.0 s bar; the plant read 2.63 s) | closed: the case reads the gate's `waiting` line and the in/out events | 3341633bd9d1 |

State: every member has its outcome. Red seen: the old case on a correct gate under a 2.5 s planted child start
(2.56 s, RED). Green: the new case on real code at full speed and slow start; RED on the plant held-env-ignored at
both; whole `selftest_treecheck_slots.py` GREEN. Check: `design/specs/2026-11-24-treecheck-slots/evidence/slow_child_start.py`
(exit 1 on the base, 0 on the fix; readings in `slow_child_start.txt`). Fresh read: PASS on `slow_child_start.py`;
`selftest_treecheck_slots.py` is FLAGGED on older bytes, so nobody reads it again.
