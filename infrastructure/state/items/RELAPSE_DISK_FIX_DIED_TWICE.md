# RELAPSE_DISK_FIX_DIED_TWICE

## spec

The incident `disk-20261130002131` (metric `disk.load_over_line`, Archmagi) was tamed at 2026-11-30 14:07Z after two
relapses in 24 h. Read from Archmagi `D:\ClaudeWork\rimmandrake\ops_watch\told.jsonl` and `series\disk.jsonl`:

- opened 00:21Z, closed 03:37Z; reopened 08:29Z, closed 13:44Z; reopened 14:07Z (tamed).
- every one of the eight acks reads "true reading, no tool at fault, nothing shed"; each "fix" was "the load falls when
  the publishes end". Two real ungated sources were found and fixed on the way (publish door checks and the Codex lane,
  RIMMANDRAKE_PACE_PUBLISH_CHECKS_BY_MACHINE_LOAD_READ_37, closed 12:21Z at 31eac7f09c). The second relapse came after
  that fix.
- at 14:30Z the load read 17 to 20 on 14 cores (line 14), spread over ordinary work: five detached runs, the Conductor
  window, the dispatch and ops ticks, Lodestar sync, scratch_reap, publishes, WSL's ioq kernel threads. CPU pressure
  (PSI some) 10 to 15 %, memory pressure under 1 %, 17 GB of 27 available. No harm was recorded at 14 to 34 on
  2026-11-30. The measured harm is at 37 to 50 for hours (ENOMEM on D:, 2026-11-29) and false timing reds at 50.

The structural fault: the alarm rings at the same line (list_dispatch.json `machine_load_per_core` times the cores)
that every launch gate steers to. The gates hold new launches at the line and let running work end, so the machine's
ordinary load hovers on the line, and every crossing reads as a fix that died. Operations can only answer "wait". An
alarm on the control line itself cannot stop relapsing.

The fix: the alarm reads its own line, `alarm_load_per_core` (list_dispatch.json), which defaults to the launch line.
The number is a looser limit on the subject of the owner's order of 6:25 AM PST 2026-11-29 ("Load limit."), so the
Conductor picks it. Recommended: 2 per core (28 on Archmagi), between the launch line and the measured harm at 37.

## verify

`python3 src/RimMandrake/Utils/selftest_ops_watch_machine_load.py` (the test `t_the_alarm_reads_its_own_line`).

## criteria

- With `alarm_load_per_core` set over `machine_load_per_core`, a load that stays between the two lines rings nothing;
  a load that stays over the alarm line rings one alarm whose cause names the alarm line.
- With no `alarm_load_per_core`, the alarm line is the launch line (no change in behaviour).
- The launch gates (lane, mod tick, hand launch, publish checks) still read `machine_load_per_core` only.
- The Conductor's number is in list_dispatch.json, logged as his act.

## refs

file: src/RimMandrake/rimflow/machine_line.py
file: src/RimMandrake/rimflow/list_dispatch.json
file: src/RimMandrake/Utils/ops_watch.py
file: src/RimMandrake/Utils/selftest_ops_watch_machine_load.py
file: design/specs/2026-11-29-machine-load-watch/boundary.md
