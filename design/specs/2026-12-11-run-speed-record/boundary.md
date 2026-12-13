# BOUNDARY: a standing record of run speed on each machine and the disk under it, Design Version 0.2.0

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

One line in `<agent storage root>/logs/rimmandrake/run_speed.jsonl` per run (key `unit`); each machine keeps its own file
in its own agent storage root. Fields: `unit`, `item`, `host` (the machine that ran it, lower case), `host_how` (where the
host was read from), `volume` (the folder under which the run's clone stood: `rm` or `rmbig`), `medium` (`ssd` or `hdd`:
what that volume was on when the run began), `disk` (`fast` or `large`, `work_disk.disk_of` of the clone path: the role of
the volume on its machine, never the kind of disk), `layout` (`before` or `after` the host's recorded disk change), `started`
(the run record's `at`), `kind` (`helper` for a slim clone, `mod` for a full clone), `clone_s`, `publishes` (how many),
`publish_s` (the sum of the door's `total_s` of the run's publishes), `publish_max_s` (the slowest one), `tree_wait_s` (the
sum of the door's wait for an independent tree), `tree_check_s` (the sum of the seconds of the door's `tree check` checks),
`tool_seconds`, `model_seconds`, `ended`. Each of these is a number, a name, or the string `UNMEASURED: <cause>`, never 0 and
never absent.

### Where a row's machine and disk come from

- **host.** The run record's `ran_on`, which the launch writes (`socket.gethostname()`). A record that began before that field
  has none; its host is the machine whose own dispatcher folder holds the record, because a launcher writes a run's record
  only into the dispatcher folder of the machine it runs on, and `host_how` says so. The rule was checked against records
  that name the host independently: Archmagi's records of runs that it started on SteveDesktop (`host` SteveDesktop) match the
  same units in SteveDesktop's folder.
- **medium.** `work_disk.medium_of(host, volume, started)` reads a table of what each machine's volumes were on, and when that
  changed. SteveDesktop: `rm` is on the NVMe throughout; `rmbig` was a volume on the hard disk until 11:25 PM PST 2026-12-12
  (`2026-12-13T07:25:00Z`) and has been a 300 GB file on the NVMe since (line
  `RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A`, rows 2.2 to 2.4). Any other machine or volume reads
  `UNMEASURED: no record of the kind of disk`.
- **layout.** `before` when `started` is earlier than the host's recorded change, `after` when it is not; a host with no
  recorded change reads `UNMEASURED: no disk change is recorded for <host>`.

## The report

`python3 src/RimMandrake/Utils/run_speed.py report` prints, per host, per kind and per measure, three comparisons (a host's
rows are never mixed with another host's), each with counts, median, mean, worst, the ratio of the medians, and the
`two_readings.decide` verdict of that ratio:

1. `hdd vs ssd`: rows whose volume was on the hard disk against rows on the NVMe from before the change (the trial page's
   question). Works 1.0, fails 5.0: PASS is 2.33 or less and FAIL 3.67 or more.
2. `after vs before`: the host's rows from after its disk change against its rows from before (the owner's question: are the
   times acceptable after the change). Works 1.0 (no slower than before), fails 2.0, so PASS is 1.33 or less and FAIL 1.67
   or more.
3. `after vs before, big volume`: the same, on the rows of the volume that changed (`disk` `large`).

The disk steps are `clone_s` and `tree_wait_s`, the writing of a tree, which only the disk decides. A host and kind read FAIL,
and tell the Conductor, only when a disk step reads FAIL in comparison 1 or 2. `publish_s`, `publish_each_s` (`publish_s` over `publishes`: one publish's seconds, whatever the run's publish count),
`tree_check_s`, `tool_seconds` and `model_seconds` print with their verdicts for context: they carry the item's own work, which differs from run to run, so a
median of them reads the mix of items as much as the disk.

The Conductor line goes where the other programs write it, `detached_helper.conductor_line` with the head `RUN SPEED`,
to `detached_helper.conductor_log_path()`. SteveDesktop has no such log (its run-end lines are relayed by Archmagi's
`run_host.relay_ends`, which relays only run ends), so on a host whose log folder is missing the line is appended to
Archmagi's log with `ssh mandrake@archmagi-wsl` (0.3 s measured). No Todoist and no phone alert.

`run_speed.py migrate` rebuilds every row of the file from its run record (the rows of 2026-12-11 to 2026-12-13 hold no
host, no volume and no medium); a row whose record is gone keeps its numbers and reads `UNMEASURED: the run record is gone`
in the new fields.

## Why the first version misread

The first version called the hard-disk volume `large` and the NVMe `fast` and compared the two by name. Since 11:25 PM PST
2026-12-12 both of SteveDesktop's volumes are on the NVMe, so a `large` row says nothing about the disk; and no row named its
machine, so Archmagi's rows (one disk, every row `fast`) and SteveDesktop's could not be told apart: every line of the report
read UNDECIDED, and the owner's question had no answer. The comparison is now by the kind of disk (`medium`) and by the
machine's own change (`layout`).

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
- **a-row-names-its-machine-and-the-disk-under-its-clone.** A record with `ran_on` gives that host; a record without it
  gives the machine that holds it, with `host_how` saying which. `volume` is the folder the clone stood in, and `medium`
  is the table's reading for that host, volume and `started`: SteveDesktop's `rmbig` reads `hdd` for a run started before
  `2026-12-13T07:25:00Z` and `ssd` from then on, `rm` reads `ssd` on both sides, a volume the table does not hold reads
  `UNMEASURED: <cause>`, never a guess. `layout` reads `before` or `after` by `started`.
- **the-report-compares-per-host-and-by-the-disk-not-by-its-name.** Rows of two hosts never mix. Within a host and kind the
  report gives counts, median, mean, worst and the `two_readings` verdict for `hdd vs ssd`, `after vs before` and `after vs
  before, big volume`; rows of another kind are not mixed in. A `large` row from after the change counts as `ssd`, never
  as a hard-disk row.
- **too-few-rows-read-undecided.** With fewer than `MIN_ROWS` rows on either side, the verdict is `UNDECIDED` and the
  counts are printed.
- **a-failing-kind-tells-the-conductor-once.** A host and kind whose disk step reads FAIL in `hdd vs ssd` or `after vs
  before` writes one line to the Conductor log (naming the host and the comparison); the same FAIL read again writes none
  until it has read otherwise.
- **migrate-rebuilds-old-rows.** `run_speed.py migrate` gives every row of the file the host, volume, medium, layout and
  start that its run record holds; a row whose record is gone keeps its numbers and reads `UNMEASURED: the run record is
  gone` in the new fields; no unit is lost or doubled, and the file is replaced whole.
- **a-slow-disk-step-tells-the-conductor.** A clone's making, or a publish's wait for its tree, that takes more than
  `SLOW_FACTOR` times the trial page's worst value for that step writes one line naming the run and the step.
- **the-line-reaches-the-conductor-log-from-this-host.** On a host with no Conductor log (SteveDesktop), the line is
  appended to Archmagi's Conductor log over ssh; when that fails the program says `NOT TOLD: <cause>` and keeps the line
  owed for the next write.
- **a-run-end-writes-its-row.** `detached_helper.return_clone` writes the run's row, and a fault in the row never stops
  the return. The launch writes `ran_on` on the run record.

## The danger the limits guard

- `MIN_ROWS` = 3 rows on each side. Danger: a verdict from one or two runs reads the items' work as much as the disk.
  Evidence: the trial page's repeats of one job differ by up to 1.54 times (`selftest_pipeline_pause.py` alone: 198.0 s
  and 128.6 s on the large disk), and a median of three cannot be moved by one outlier run.
- `SLOW_FACTOR` = 2.0 times the trial page's worst large-disk value (slim clone 25.4 s, full clone 86.1 s, fresh tree
  91.4 s). Danger: a run whose disk step is far beyond anything the trial saw means the machine is in a state the trial
  did not measure (ten runs at once on the large volume is listed there as not measured), and the owner's order is to
  watch exactly that. Evidence: the largest spread of one job between two trial repeats is 1.54 times, so 2.0 is above
  the spread the trial itself shows.
- `after vs before` fails at 2.0 (works 1.0). Danger: a disk change that left runs slower than before, passed as fine. Evidence:
  the same job differs by up to 1.54 times between two repeats on one disk, so a ratio of 1.67 or more (2/3 of the way to 2.0)
  lies above that spread; below 1.33 the times are no slower than before. Between them the look named in the verdict
  decides.
- The row's seconds are measured, not limited. No limit stops any run.

## Offline simulation: yes

- The test feeds recorded rows: temporary run records, a temporary door log and a temporary Conductor log, with the
  disk of a path decided by the same patch of `work_disk._dev` that `selftest_work_disk.py` uses. Not simulated: the
  ssh append to Archmagi's log (the real route is read once, live, after landing).
