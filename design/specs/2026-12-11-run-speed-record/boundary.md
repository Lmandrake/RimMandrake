# BOUNDARY: a standing record of run speed on SteveDesktop's large disk, Design Version 0.1.0

Code: `src/RimMandrake/Utils/run_speed.py` (rows, report, the Conductor line), `work_disk.disk_of` (which disk a clone
path is on), and `rimflow/detached_helper.py` (it times the clone's making into the run record as `clone_s`, and writes
the run's row in `return_clone`). Line `RIMMANDRAKE_A_STANDING_RECORD_OF_RUN_SPEED_ON_STEVEDESKTOP_S`, written Fri
2026-12-11. Each promise has a check of its name in `src/RimMandrake/Utils/selftest_run_speed.py`.

## Why

- The owner, about 4:40 PM PST 2026-12-11: "Let's watch the speed of items on the big disk carefully on Steve desktop."
- The one-time trial (`design/specs/2026-12-11-stevedesktop-two-disks/measurements.md`) put helper runs on the large
  disk. The trial's cost estimate holds only if real runs read the same: a slim clone 25.4 s, a full clone 86.1 s, a fresh
  tree 91 s on the large disk.
- The records that existed before this page: each detached run's record in `dispatcher/detached/<unit>.json` (clone path,
  `clone_how`, `model_seconds`, `tool_seconds`) and the publish door's own line per publish
  (`<agent storage root>/logs/rimmandrake/publish_door.jsonl`, `door_timing.py`: `run`, `total_s`, `tree_wait_s`,
  `checks`). They hold no time of the clone's making and no job kind. This page builds on both and adds only
  `clone_s` and `clone_kind` to the run record.

## The row

One line in `<agent storage root>/logs/rimmandrake/run_speed.jsonl` per run (key `unit`): `unit`, `item`, `disk`
(`fast` or `large`, `work_disk.disk_of` of the clone path), `kind` (`helper` for a slim clone, `mod` for a full clone),
`clone_s`, `publishes` (how many), `publish_s` (the sum of the door's `total_s` of the run's publishes),
`publish_max_s` (the slowest one), `tree_wait_s` (the sum of the door's wait for an independent tree), `tree_check_s`
(the sum of the seconds of the door's `tree check` checks), `tool_seconds`, `model_seconds`, `ended`. Each of these is a
number or the string `UNMEASURED: <cause>`, never 0 and never absent.

## The report

`python3 src/RimMandrake/Utils/run_speed.py report` prints, per kind and per measure, the rows of the large disk against
the rows of the fast disk: counts, median, worst, the ratio of the medians, and the `two_readings.decide` verdict of
that ratio. Works 1.0, fails 5.0: the readings stated on the trial page, so PASS is 2.33 or less and FAIL 3.67 or more.

The disk steps are `clone_s` and `tree_wait_s`, the writing of a tree, which only the disk decides. A kind reads FAIL, and
tells the Conductor, only when a disk step reads FAIL. `publish_s`, `tree_check_s`, `tool_seconds` and `model_seconds` print
with their verdicts for context: they carry the item's own work, which differs from run to run, so a median of them reads
the mix of items as much as the disk.

The Conductor line goes where the other programs write it, `detached_helper.conductor_line` with the head `RUN SPEED`,
to `detached_helper.conductor_log_path()`. SteveDesktop has no such log (its run-end lines are relayed by Archmagi's
`run_host.relay_ends`, which relays only run ends), so on a host whose log folder is missing the line is appended to
Archmagi's log with `ssh mandrake@archmagi-wsl` (0.3 s measured). No Todoist and no phone alert.

## ACCEPTS (the only inputs this is built for)

- **a-finished-detached-run-record.** A record with `status` `finished` and a `clone` path under the fast root or the
  large root. A record of another shape (a clone given to the run, a path under neither root) gives a row whose `disk`
  is `UNMEASURED: <cause>`.

## DOES NOT SURVIVE (not promised)

- **the-door-log-lost.** A door log that cannot be read gives `UNMEASURED: the door log could not be read` in the
  publish fields; it never gives 0.
- **scratch-clones.** A worker's scratch tree (`scratch`) is no detached run and has no row.
- **a-run-ended-before-this-page.** A run that ended before `clone_s` existed has `clone_s` `UNMEASURED`. Its other
  fields are read from the records and the door log, so the fast disk's history stands from the first row.

## PROMISES (each one is owed a test of the same name)

- **a-row-reads-its-disk-from-the-clone-path.** `work_disk.disk_of` says `large` for a path under the big root,
  `fast` for one under the fast root, and `None` (with the cause) for any other path. The row uses it and no second rule.
- **a-value-not-measured-is-written-unmeasured.** A record with no `model_seconds`, a run with no door line, a reused
  clone, an unreadable door log: each field reads `UNMEASURED: <cause>`, never 0, never absent.
- **a-row-sums-the-publishes-of-its-run.** Two door lines of one unit give `publishes` 2 and the sums of their seconds;
  a door line of another unit changes nothing.
- **a-run-has-one-row.** A run's row is written once: a second write of the same unit adds no line.
- **the-report-compares-the-disks-by-kind.** Rows of one kind on both disks give counts, median, worst and the
  `two_readings` verdict of the ratio; rows of another kind are not mixed in.
- **too-few-rows-read-undecided.** With fewer than `MIN_ROWS` rows on either side, the verdict is `UNDECIDED` and the
  counts are printed.
- **a-failing-kind-tells-the-conductor-once.** A kind whose ratio reads FAIL writes one line to the Conductor log; the
  same FAIL read again writes none until it has read otherwise.
- **a-slow-disk-step-tells-the-conductor.** A clone's making, or a publish's wait for its tree, that takes more than
  `SLOW_FACTOR` times the trial page's worst value for that step writes one line naming the run and the step.
- **the-line-reaches-the-conductor-log-from-this-host.** On a host with no Conductor log (SteveDesktop), the line is
  appended to Archmagi's Conductor log over ssh; when that fails the program says `NOT TOLD: <cause>` and keeps the line
  owed for the next write.
- **a-run-end-writes-its-row.** `detached_helper.return_clone` writes the run's row, and a fault in the row never stops
  the return.

## The danger the limits guard

- `MIN_ROWS` = 3 rows on each side. Danger: a verdict from one or two runs reads the items' work as much as the disk.
  Evidence: the trial page's repeats of one job differ by up to 1.54 times (`selftest_pipeline_pause.py` alone: 198.0 s
  and 128.6 s on the large disk), and a median of three cannot be moved by one outlier run.
- `SLOW_FACTOR` = 2.0 times the trial page's worst large-disk value (slim clone 25.4 s, full clone 86.1 s, fresh tree
  91.4 s). Danger: a run whose disk step is far beyond anything the trial saw means the machine is in a state the trial
  did not measure (ten runs at once on the large volume is listed there as not measured), and the owner's order is to
  watch exactly that. Evidence: the largest spread of one job between two trial repeats is 1.54 times, so 2.0 is above
  the spread the trial itself shows.
- The row's seconds are measured, not limited. No limit stops any run.

## Offline simulation: yes

- The test feeds recorded rows: temporary run records, a temporary door log and a temporary Conductor log, with the
  disk of a path decided by the same patch of `work_disk._dev` that `selftest_work_disk.py` uses. Not simulated: the
  ssh append to Archmagi's log (the real route is read once, live, after landing).
