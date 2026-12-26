# Machine load watch: ops watch rings when a machine stays over its load line, and a hand launch holds there, boundary page

Version 0.3.0.

Code: `src/RimMandrake/rimflow/machine_line.py` (the line and the two verdicts), with its seams in
`src/RimMandrake/Utils/ops_watch.py` (`load_hosts`, `load_text`, `load_reading`, called from `c_disk`; the target
`disk.load_over_line` in `src/RimMandrake/Utils/ops_watch_rules.json`), `src/RimMandrake/rimflow/detached_helper.py`
(`hand_load_hold`, `LOAD_READER`, `main`'s `--despite-load`, `launch_on_host`) and `src/RimMandrake/rimflow/run_host.py`
(`plan` `despite_load`). Tests: `src/RimMandrake/Utils/selftest_ops_watch_machine_load.py` (the real `ops_watch.py run
--family disk` CLI with each machine's reading stood in) and `src/RimMandrake/Utils/selftest_ops_alarm_line.py` (the
alarm's own line, run whole by the first). The hand launch's hold has its own page and tests:
`design/specs/2026-11-29-hand-launch-load-hold/boundary.md`. Item:
`RIMMANDRAKE_WATCH_MACHINE_LOAD_OPS_MEASURES_NONE_HAND_LAUNCHES_SKIP`.

Why: on 2026-11-29 Archmagi's load read 38 to 50 on 14 cores for hours and nothing rang. Ops watch had no load reading
and no load rule, and `detached_helper.py launch` (the Conductor's hand launches) read no load, so only the lane tick
and the mod tick held new starts. Under that load `rm-family-clean.service` failed with ENOMEM on D: at 4:02 AM PST, and
a copy to D: that ran out of memory ended a vv matrix rerun at 5:00 AM PST. The owner: "Why is archmagi's limit so
high?! Stop dispatching new work please until it reduces. This is crazy. I thought dispatch and operations were
supposed to handle precisely this. Load limit."

## The rule

A machine's line is `list_dispatch.json` `machine_load_per_core` times its cores: the key that the lane's own gate
(`list_dispatch.machine_load`) reads, so the lane, the mod tick (through the lane's line), ops watch and a hand launch
hold at one line.

- Ops watch, on each pass of its disk family, reads the 1, 5 and 15 minute load averages of this machine and of each
  host of `list_dispatch.json` `hosts` (over ssh, through `run_host.HOSTS`). It writes `disk.load5_<machine>` and
  `disk.load_over_line`, the count of machines whose 5 minute and 15 minute loads are both at or over their ALARM line:
  `alarm_load_per_core` times the cores (`machine_line.alarm_line_of`), or the launch line when that key is absent. The
  alarm has its own line because the launch gates steer the load to the launch line: an alarm on that same line rang on
  the ordinary load of running work, and incident disk-20261130002131 relapsed twice in 24 h on 2026-11-30 with eight
  acks that could only say wait (item RELAPSE_DISK_FIX_DIED_TWICE). Nothing that launches reads the alarm line. Over
  0 it rings one alarm (`OPS_MACHINE_LOAD_SHED_OVER_LINE`); the alarm machinery files it once and re-arms after four clear
  passes. The 15 minute average is what says that the 5 minute load has stayed over the line: a burst of builds lifts
  the 5 minute average and not yet the 15 minute one.
- A hand launch (`detached_helper.py launch` with no `--by-program`) on this machine holds while the larger of the 1 and
  5 minute load averages is at or over the line (the lane gate's reading). Where no list-tick drain runs, the hold exits
  2 and names its paths to pass: later, another machine (`--host`), or `--despite-load "<why>"`, which starts the run
  and keeps the reason and the reading on its run record; where the list tick's drain runs, a held hand launch is queued
  instead (exit 3) and started when the load falls (`design/specs/2026-12-15-hand-launch-queue/boundary.md`). A `--host`
  launch passes the reason to the host's own launcher, which holds at the host's own line.

Offline simulation: yes. The ops watch test runs the real `ops_watch.py run --family disk` CLI into a temporary store
with each machine's reading stood in (`RM_OPS_LOADAVG`), and reads the alarms file. The launch test runs the real
`detached_helper.main` with the load reader and `launch()` stood in.

## The disk in the load

The disk stall (`/proc/pressure/io`, the "full" line's avg60) is the share of time in which every WAITING task waits on
the disk. On a WSL with few tasks, one `git` or `cp` makes the stall high while the CPUs and the disk have room. So
`machine_line.machine_load` counts the stall (`DISK_WEIGHT` times) only when `machine_line.disk_jam` finds a jam:
Windows' deepest physical disk queue is at or over `JAM_DISK_QUEUE`, or WSL's 1 minute load average less the busy CPUs is
at or over `JAM_BLOCKED_PER_CPU` for each WSL CPU. Beside a calm disk the stall adds nothing. A disk queue or a WSL load
that could not be read is no calm disk: the stall counts, as it does when Windows cannot be read at all.

## ACCEPTS

- `machine_line.parse(text)`: `REMOTE_CMD`'s output (optional `WIN` mark and Windows busy/queue/CPUs/disk queue line, whose fourth figure can be absent, then
  `/proc/loadavg`, `nproc`, and optional `/proc/pressure/cpu` and `/proc/pressure/io` lines; also accepts the plain
  two-line `cat /proc/loadavg; nproc` output as a WSL-only reading).
- `machine_line.read_local()`: this machine's whole-machine load (`machine_line.loadavg()`, which smooths Windows' CPU
  counters plus WSL CPU pressure and weighted disk stall and falls back to `os.getloadavg()` with 1-minute load floored
  by `stand_in_load1` when Windows cannot be read; a stubbed `os.getloadavg` passes through for tests) and
  `os.cpu_count()`.
- `machine_line.line_of(cores, cfg)`, `alarm_line_of(cores, cfg)`, `sustained_over(reading, cfg)`, `hand_hold(reading, cfg, host)`,
  `over_line(reading, cfg)`: `cfg` is `list_dispatch.json` as a dict, read from disk when absent. `over_line` is the
  reading of `hand_hold` (the larger of the 1 and 5 minute loads at or over the line) as a verdict, read by `./publish`'s
  check line (`treecheck_slots.load_over`; its promises and tests are on
  `design/specs/2026-11-24-treecheck-slots/boundary.md`).
- `RM_OPS_LOADAVG`: a JSON object `{machine key: text}` that stands in for every machine's reading (a test).
- `detached_helper.LOAD_READER`: a function that returns a reading (a test). Without it, a test's stand-in `launch()`
  reads no machine.

## DOES NOT SURVIVE (not handled)

- **a-host-without-proc-loadavg.** A host whose shell has no `/proc/loadavg` or `nproc` (not Linux) reads UNMEASURED on
  every pass.
- **a-load-from-outside-wsl-when-windows-cannot-be-read.** When Windows' CPU counters cannot be read (timeout, missing
  PowerShell, or an older host that sends no `WIN` line), the reading falls back to WSL's own load averages and
  `stand_in_load1` (`source: "wsl"`), so Windows work outside WSL (a game, a Windows build) is not in that stand-in
  reading.

## PROMISES (each one is owed a test of the same name)

- **a-load-that-stays-over-the-line-rings-one-alarm.** With this machine's 5 and 15 minute loads over its line, the
  real disk pass writes `disk.load_over_line` 1, MEASURED, with a cause that names the machine and its loads, and the
  alarms file holds the alarm for it.
- **a-burst-that-has-not-stayed-rings-nothing.** With the 5 minute load over the line and the 15 minute load under it,
  the pass writes 0 and holds no alarm.
- **one-sample-after-a-gap-rings-nothing.** A host's Windows-side reading is one sample. When the averages restart (the
  first sample, or a gap over 15 minutes), the pass rings only if the sample before the gap, at most 45 minutes old
  (`ops_watch.HELD_GAP_MAX_S`), was over the alarm line too. The next pass's sample decides. Test:
  `selftest_ops_watch_machine_load.py`, the `gap:` checks.
- **one-sample-over-the-line-rings-nothing.** Between restarts too, a host rings only if the sample of the pass before
  was over the alarm line: a pass comes about every 11 minutes, so one sample alone lifts both averages over the line.
  Test: `selftest_ops_watch_machine_load.py`, the `spike:` checks.
- **a-jammed-disk-holds-launches-when-windows-cannot-be-read.** With no Windows reading, the 1 minute load is WSL's own
  or WSL's weighted CPU and disk stall, whichever is larger (`machine_line.stand_in_load1`), here and on a host. Test:
  `selftest_machine_load_whole.py`.
- **a-stall-beside-a-calm-disk-adds-nothing.** The three readings of Guardian of 2026-12-25 about 6:50 PM PST (62% busy,
  stall 13 to 20, disk queue 0.9, WSL load 7) read as busy CPUs plus Windows' queue, under the line of 22.5, here and on
  a host. Danger: the stall added 6 to 9 there, and launches waited on a machine with seven idle CPUs. Test:
  `selftest_machine_load_whole.py`, the `calm:`, `busy:` and `local:` checks.
- **a-jammed-disk-closes-the-line-with-idle-cpus.** The jam of 2026-12-12 (20% busy, stall 68) reads at or over 22.5 with a
  disk queue of 16 or of 54, with 51 blocked tasks beside a short queue, and with a disk queue that could not be read.
  Test: `selftest_machine_load_whole.py`, the `jam:` checks.
- **a-machine-that-cannot-be-read-is-unmeasured-never-zero.** A machine with no reading reads UNMEASURED and is named
  under `unread`; with no machine read, `disk.load_over_line` is UNMEASURED and holds no alarm.
- **each-host-is-read-at-its-own-line.** A host of `list_dispatch.json` `hosts` is read too, against its own cores: a
  host over its line rings while this machine is under its line.
- **a-pass-off-the-live-store-never-reaches-a-real-host.** A pass whose store is not the live store (a test, a sample)
  runs no ssh: each host reads UNMEASURED and says why, and this machine is still read.
- **the-load-series-reaches-the-digest.** `disk.load5_here` and `disk.load_over_line` stand in the pass's digest, and
  the token-blind digest's allow-list names them.
- **the-line-is-the-lanes-own.** `machine_line.line_of` is `machine_load_per_core` times the cores, the same key the
  lane gate reads; a missing or bad key or core count is no line, with its cause.
- **the-alarm-reads-its-own-line.** With `alarm_load_per_core` over `machine_load_per_core`, a load that stays between
  the two lines rings nothing, and a load that stays at or over the alarm line rings, with a cause that names the alarm
  line and its key; the load point carries `alarm_line` beside `line`. With no `alarm_load_per_core`, the alarm line is
  the launch line. A value that is not a number at or over `machine_load_per_core` is no verdict, with its cause. The
  hand hold and the publish check line still hold at the launch line.
- **the-alarm-name-mints.** The target's name mints as an item name.

## LIMITS

- `machine_line.JAM_DISK_QUEUE` (8) and `JAM_BLOCKED_PER_CPU` (1.0): where a disk stall starts to count. Danger: under a jam
  each new run joins the stall (2026-12-12: 16 to 24 runs on one hard disk). Evidence: the shortest queue read in that jam
  was 16 and the longest on a calm disk 1.25; the jam's WSL load was 58 over the busy CPUs on 18 CPUs, a calm one is under 0.

- `list_dispatch.json` `alarm_load_per_core`: the alarm's line. Danger: on 2026-11-29 Archmagi ran at 37 to 50 on 14
  cores for hours, rm on D: returned ENOMEM (4:02 AM PST) and a copy to D: ran out of memory (5:00 AM PST); at 50 timing
  tests read false reds (2026-11-23). On 2026-11-30 the load ran 14 to 34 for 5 h with no harm recorded. The number is
  the Conductor's pick (RELAPSE_DISK_FIX_DIED_TWICE); until then it equals `machine_load_per_core`.

- `ops_watch.LOAD_SSH_MAX_S` (30 s): the hang guard of one ssh reading of a host, the seat probe's own bound through the
  same door (`steve_seat_probe`). Danger: a hung host holds the disk family past the sense beat's kill. Evidence: a hung
  host held the seat probe's 30 s ssh to the beat's kill on every beat (`steve_seat_probe`'s docstring). Inside a beat
  the ssh ends `LOAD_SSH_RESERVE_S` before the beat's kill, so the beat, not this number, bounds it there. The time a
  reachable host takes to answer is UNMEASURED.
