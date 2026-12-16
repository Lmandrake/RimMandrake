# Whole waste read: treecheck_slots.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 43.
Read all 686 lines (37,522 bytes) at origin/main `07ec197718145b8072b6983d56c76fe90a0c1e06` on
2026-12-16 07:13-07:24 PST, on the Work Desktop (macOS), by detached waste worker w10. Source SHA256 read:
`7798e292598dc7272cdba51728c0ce579c39ae3e10719d881bbf504494b65a92`; after the fix:
`ea54d0e3808e85d5fd10d43daeb1ae3dce382b8a4b600aa4ed20d7206bda0521`.

## Before the read

The newest clean record of this file is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, 2026-11-30
(cleanCount 3); the later flag at `infrastructure/state/code_review/flags/BENCH.jsonl` (2026-12-03, the delayed-ticket
admission repair) remains debt. No report in `reads/` covered this file. The source's newest commit was
`01170049ea38e632d8fde11c0898dbebd95d0055`.

## Recurring callers

- Timer chain (queue.json): `rm-clone-return.timer` -> `rm-clone-return.service` -> `detached_helper.py` ->
  `guiding_prose.py` -> `publish.py` -> this file. Every `./publish` takes `Gate.take` for its tree checks and
  `check_slot` once per door check.
- `check_slot` with the default load passes `load_cap` as the gate's load reader unless `rm-door-checks.slice`
  bounds the door (`door_cgroup.bounded_info`). `Gate.take` calls `_read_load` on every poll (`POLL_S = 0.2` s) of
  every waiting check, so `load_cap` runs about 5 times a second per waiting check.
- `test_budget.py` (fit of a test budget) calls `load_cap`; `door_reads_refresh.py` calls `load_over`.

## Measured findings

- **Repeated load reading, wasteful, fixed.** `load_cap` called `load_over`, which reads the machine load
  (`machine_line.read_local` -> `loadavg` -> `machine_loadavg`: a read and JSON parse of `machine_load.json`, and a
  Windows reading every `CACHE_S` = 30 s), and then read the load again for the alarm line. Measured with a counting
  stand-in reader at load 20 on 14 cores: 2 readings per call before, 1 after; at load 10 (under the line) 1 before and
  after; at load 28 (alarm) 2 before, 1 after. Over the launch line that halves the load reads on the 0.2 s poll path of
  every waiting check. The two readings could also straddle a cache refresh and judge the launch line and the alarm
  line on different loads; one reading removes that. Caps and why texts are unchanged on the recorded readings.
  `t_load_cap_reads_the_load_once` failed on the old code ("load 20 took 2 readings (want 1)", "load 28 took 2
  readings") and passes on the new.

The wall time saved per poll on SteveDesktop or Archmagi: COULD NOT LOOK (macOS has no `/proc` and no Windows side;
`machine_loadavg` was not run live here, to keep the live cache file untouched).

## Other categories

- **Dead code:** none met the bar. `read_cpu_idle(sample_s=...)` has no caller passing `sample_s` in `src/` (0 call
  sites); polish, left. `DROPS_MARK` is read by `publish_watchdog.py`; `PastDeadline` by `publish.py`.
- **Two deciders:** `publish_watchdog.py` keeps its own copy of `DROPS_MARK` ("[drops]"), with a comment naming this
  file as its source. Listed, not fixed: the watchdog's file is outside this read.
- **Growth with no bound:** queue tickets are removed by their waiter, or by the next waiter when no lock holds them;
  slot files are fixed in count. None found.
- **Per-poll work:** each poll of a waiting check also lists the queue folder and probes each ticket's flock, and
  `_holders` probes every slot when a load cap holds. Counts were not measured under a live line of waiters: NOT READ.

## Tests

`python3 src/RimMandrake/Utils/selftest_treecheck_slots.py` on macOS: before the change 73 ok, 5 red; after, 76 ok
(the 3 new rows), the same 5 red. The 5 reds (a-wider-waiter-takes-a-slot-no-earlier-waiter-can-take,
a-waiter-reads-the-machine-count-at-each-report, a-waiting-publish-whose-work-is-on-main-ends-clean,
at-most-one-recovery-publish-runs, ordinary-waiters-still-move-beside-recovery) fail on unchanged origin/main the
same way: pre-existing on this host (the first reads `/proc/<pid>/environ`, which macOS lacks; the others were not
diagnosed). They were not run on Linux in this read.

## What is NOT READ

The boundary page `design/specs/2026-11-24-treecheck-slots/boundary.md` was read only for its load and alarm entries.
The selftest (position 191 in the queue) was read only around the load cases. No live publish, game or bridge was
touched.
