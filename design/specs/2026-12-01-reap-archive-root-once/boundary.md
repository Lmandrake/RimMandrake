# BOUNDARY: a reap pass reads its archive root once, and its cgroup keeps a memory line, Design Version 0.1.0

Code: `read_archive_root`, `archive_root`, `RootUnknown`, `ROOT_READ_WAITS_S` and `_ARCHIVE_ROOT` in
`src/RimMandrake/Utils/scratch_reap.py`, with their calls in `run` and `main`; `MemoryHigh` in
`src/RimMandrake/Utils/systemd/rm-scratch-reap.service`; `sanity_item` in `src/RimMandrake/rimflow/signal_watch.py`.
Item: `RIMMANDRAKE_SLIM_SCRATCH_REAP_MEMORY_EIGHT_GIG_EVERY_HOUR`, written Tue 2026-12-01.

Tests: the archive-root promises in `src/RimMandrake/Utils/selftest_scratch_reap_archive_root_once.py`; the memory line
in `src/RimMandrake/Utils/selftest_scratch_reap_unit_priority.py` check (2); the alarm's item in
`src/RimMandrake/rimflow/selftest_signal_watch.py` `test_sanity`.

## Why

- On Archmagi the reap of 2026-12-01 1:17 AM PST ended with one failure. Its call of
  `~/dev/Lodestar/bin/lib/agent_storage.py`, on drvfs, died with `OSError: [Errno 12] Cannot allocate memory`. So
  `/home/mandrake/.seat-tmp/BENCH/tmpza8ifnsv` was not archived, the unit exited 1, and the Dispatcher escalated
  `scratch:sanity:end`. Each ARCHIVE row and the end-of-run manifest started that subprocess again.
- The escalation named `OPS_SCRATCH_DIRT_MEASURE_AT_END`, an item never filed. ops_watch holds the alarm as
  `OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ` (alarms.json).
- Measured on the 2:03 AM PST run of 2026-12-01 (cgroup memory.stat every 2 s): the reaper's Python heap peaked at
  70 MB and the anon memory of the whole unit at 60 MB. The rest of its 5.4 to 10.7 GB peak was file cache (up to
  4.3 GB in that run; `git ls-tree -r -l origin/main` maps 850 MB of pack) and reclaimable slab (1 GB).
- 70 of the 103 minutes in which another process on Archmagi met a drvfs ENOMEM (journal, 2026-11-26 to 2026-12-01)
  fell inside a reaper run. Reaper runs fill 38 % of that time, so that rate is about 3.5 times the rate outside a run.
  Other hourly jobs also start near the top of the hour, so this reading does not prove the cause.

## The danger the limits guard

- **`ROOT_READ_WAITS_S` (5 s, then 30 s).** A hang guard against a drvfs ENOMEM that does not clear. After the
  waits, the pass goes on, and each ARCHIVE row waits for the next pass. Only a failed read waits.
- **`MemoryHigh` on the unit.** It guards the other processes of a 27 GB machine against the file cache and slab that
  the reaper charges to its cgroup, 5.4 to 10.7 GB each hour. Over the line, the kernel reclaims the reaper's own clean
  pages first. The line is far above the reaper's real need: 70 MB of heap, and the git children that map 850 MB of
  pack. The reading of the line is in the unit's comment beside it.

## ACCEPTS (the only inputs this is built for)

- **an-apply-pass.** `scratch_reap.py --apply`, which reads the root at its start. A dry pass, and a test that calls
  `preserve` alone, read the root at its first use, once.
- **an-agent-storage-exit.** `leftovers.default_archive_root` returns the root or exits (`SystemExit`) with its cause.

## DOES NOT SURVIVE (not promised)

- **a-root-read-that-hangs.** A read that never returns stops the pass. leftovers.py's own 60 s subprocess bound ends it.
- **a-root-unknown-for-many-passes.** Each pass refuses its ARCHIVE rows with the cause, and writes the cause in
  `last_run.json` (`archive_root_error`). No alarm counts the passes. The growing refused bytes reach the sanity lines.

## PROMISES (each one is owed a test of the same name)

- **the-root-is-read-once-a-pass.** A pass that archives two rows and writes its run manifest reads agent storage once.
- **a-short-root-failure-is-retried.** One failed read, then the read again after a wait, and the archive lands.
- **a-lasting-root-failure-fails-the-rows-not-the-unit.** A read that fails after every wait refuses each ARCHIVE row
  with the cause, deletes each row that needs no archive, writes the run manifest in the state dir, names the cause in
  `last_run.json`, and exits 0.
- **the-unit-holds-a-memory-line.** The repo unit sets `MemoryHigh` between 1G and 4G, with its danger named beside it
  (`selftest_scratch_reap_unit_priority.py` check (2)).
- **the-alarm-names-the-held-item.** The `scratch:sanity:<end>` alarm names the item that alarms.json holds for the rule
  `SCRATCH_DIRTY_<END>`. With none held, it says so and names the rule (`selftest_signal_watch.py` `test_sanity`).
