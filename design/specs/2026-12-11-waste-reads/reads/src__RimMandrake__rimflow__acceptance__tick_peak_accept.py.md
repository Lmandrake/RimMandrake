# Whole waste read: tick_peak_accept.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 171.
Read all 96 lines (4,655 bytes) at origin/main `13ccb9c3796bc8976e5374de3b1b43d6d219b2d5` on
2026-12-16, 9:24 AM PST, on the Work Desktop. Source SHA256:
`2c93284235318c385f25a45f6450595d2ade9b81e18bccbbec0a238d60716ae1`.

## Before the read

The file exists. Its newest commit is `2793096fc9` (2026-11-30). The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:95` (2026-12-01), the queue's old read; its sha256 equals
the source now. No `reads/` report and no clean record after 2026-12-11 covers this file, so this read was owed.
No flag is recorded for the file.

## Recurring callers

- `src/RimMandrake/Utils/ops_watch.py::tick_peak_reading` (line 4638) imports this module and calls
  `journal()`, `ticks()` and `verdict()` once per pass of the `maturation` family (`c_maturation`, line 4737).
  That family runs in the sense phase (`src/RimMandrake/Utils/systemd/metronome_phases.json`, `families:
  ops_watch.FAMILIES`), on `rm-metronome-sense.timer`: `OnUnitInactiveSec=60s`, so at most one pass a minute
  plus the pass's own run time. This is the timer path that makes waste significant.
- `main()` was the outcome check (`cmd:`) of `RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG`, run by
  `rm-list-effect.service`. That item closed on 2026-12-06 (`infrastructure/state/ledger/events/BENCH.jsonl:54845`,
  "HOLDS: newest 3 launching ticks 453, 644, 701 MB"). No open item names the check now.
- The queue's static chain (`rm-clone-return.timer` → `detached_helper.py` → `handoff_record.py` → `ops_watch.py`)
  is an import chain only; the call in that chain is the same `tick_peak_reading`.

## Findings

- **Within the file, one run: no wasteful work, measured.** One `journalctl` start per run (count in the source:
  `journal()` has one `subprocess.run`), one pass over the lines in `ticks()`, and one pass over the rows in
  `verdict()`. On a synthetic week of one tick a minute (20,244 lines, 2.4 MB, 10,080 ticks, 84 launching ticks),
  `ticks()` took 0.099 s with a traced allocation peak of 5.4 MB, and `verdict()` took 0.0001 s
  (`python3` with `tracemalloc` and `time.perf_counter`, this Mac). The `-g FILTER` keeps the read to the lines
  that `ticks()` parses. The `journalctl` call itself: COULD NOT LOOK on this Mac (no systemd journal); the
  docstring's 0.9-1 s is the 2026-11-30 Archmagi measurement, not mine. No fix.
- **A requirement that is gone (`stale-requirement`), listed, not fixed.** The file guards "its 1G memory limit"
  (line 2) with `LIMIT_MB = 1000.0` and `LAUNCH_MB = 900.0` (lines 22-23). Commit `9ef3dd6cef` (2026-12-11) raised
  `rm-maturation-dispatch.service` to `MemoryMax=3G` and wrote in the unit: "1G was no guard but a fault: 1,214 of
  16,891 ticks (user journal, 14 days to 2026-12-11) reached 1G". The danger these numbers guard (a tick at the
  unit's cap) now sits at 3G, so a reading of "fails" at 1000 MB no longer means a tick at its limit. The fix
  changes what a check reads, so it is not small by this job's brief: the owner of the reading decides whether the
  check retires or moves its lines to the new cap.
- **Wasteful work on the timer path (`wasteful`), listed, not fixed; the fix is outside this file.**
  `ops_watch.tick_peak_reading` runs the journal read on every sense pass, but no program now reads its output:
  `ops_watch_rules.json` holds 0 rules on `maturation.tick_peak_mb` (`grep -c tick_peak`), no `live` ledger line
  names `tick_peak_holds.json` (0 of the `"event":"live"` lines, all shards), and `git grep` finds no reader of
  `tick_peak_holds.json` or `maturation.tick_peak_mb` outside `ops_watch.py` and its tests. Cost: one
  `journalctl --since -7d` start per sense pass, at most 1,440 a day by the timer; the per-call time is COULD NOT
  LOOK here (recorded 0.9 s on Archmagi on 2026-11-30). Removing or gating the reading changes `ops_watch.py` and
  what Operations reads, so it is reported, not made.
- **Dead code (`dead`): none.** `verdict(..., launches)` is reached by `ops_watch.py:4652`; `main()` is a command a
  person or a future outcome check runs; every constant is read.
- **Two deciders of one fact (`duplicate-decider`): none in this file.** `ops_watch.tick_peak_reading` recomputes
  `recent` and `launch` slices after `verdict()` (lines 4654-4655) for its output fields; they are the same slices,
  not a second decision.
- **Growth with no bound (`unbounded-growth`): none.** The file writes nothing; the journal is systemd's and its
  read is bounded by `--since -7d`.

## Tests

`python3 src/RimMandrake/rimflow/selftest_own_cgroup.py` before the read: `0 of 51 checks failed`, exit 0
(its tick-peak cases included). No code changed, so no after run and no fresh read is owed.

## NOT READ

The live journal and the real `journalctl` wall on Archmagi (no systemd on this Mac; no ssh attempt was made).
Whether `rm-metronome-sense.timer` is enabled and how many sense passes ran per day: not measured.
The two listed findings carry no daily savings figure of my own.
