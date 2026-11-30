# WB-machine-Archmagi-20261130-104226

State: done. 1 member, 1 closed.

- `RIMMANDRAKE_PACE_PUBLISH_CHECKS_BY_MACHINE_LOAD_READ_37`: step A keep; step B shaped (`cmd:python3
  src/RimMandrake/Utils/selftest_publish_load_pace.py`, 7 FAIL on origin's code); step C fixed at 5aa2059fd7 (the
  door's check line reads machine_line.over_line: over the line no check starts while another holds a slot, a publish
  always moves; codex_lane.plan starts no unit or lander over the line), polish b33a2dc72b, mutant harness repair
  31eac7f09c (13 of 13 plants caught). Closed at 31eac7f09c.
- Filed: fresh reader RIMMANDRAKE_READ_FIX_5AA2059FD7_WITH_FRESH_EYES. No blind review owed (new_machinery_review).
- Note on RIMMANDRAKE_SWITCH_CODEX_LANE_ON_WHEN_ARCHMAGI_LOAD_FALLS: the lane now holds itself over the line.

Next: nothing in this bundle.
