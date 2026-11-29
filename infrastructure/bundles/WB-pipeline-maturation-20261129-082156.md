# WB-pipeline-maturation-20261129-082156: state

One member: RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG (class REAL). The tick runs on Archmagi
(rm-maturation-dispatch.service, MemoryMax=1G); this run is on SteveDesktop and reaches Archmagi as mandrake@archmagi-wsl.
Evidence: Archmagi /mnt/d/ClaudeWork/scratch/tickmem2/ (samplers, tracemalloc dry ticks); SteveDesktop
/mnt/d/ClaudeWork/scratch/tickmem_steve/ (CPU profiles, base vs fixed relate).

## Done (one cause group: the tick's memory grew with the size of its records)

- 3aa5ce9bef: the relation relates rows one old commit at a time and drops each commit's reads; cs_units leaves no cycle;
  a repeated identical relate answers from the first (the forecast).
- cf0de55ece: C# parses share their words and arity sets (FlowWorks 554 files: 124.6 -> 56.9 MB held).
- 1fdba068d6: a ledger replay keeps no historical override notice (24 MB a replay); the OWNER shard cache keeps bytes (62 MB).
- b19f7c1d64: the ticket preflight freezes the heap before it forks (a launching tick's child copied the tick's pages).
- e9cc493097: the relation parses a Python file once per content (relate CPU 72 -> 48 s on the same state).
- polish: e92402a3d3 (none with prose), a10c615a2f (page lines).

## Readings

- Dry tick on Archmagi, max RSS: 581-698 MB before, 397 MB after the first three fixes.
- Live, 04:41-05:16 PST 2026-11-29 (no experiment running): peaks 478-822 MB; anon 380-440 MB; file 38-243 MB.
- tick_peak_accept at 05:19 PST: exit 1: the 3 newest launching ticks (02:25, 03:22, 04:19, before b19f7c1d64) at 1024 MB;
  median wall 164 s (Archmagi load average 28-50 from other runs' publish checks).

- Live, 06:05-06:25 PST (load 21-38): peaks 486-906 MB; anon 365-452 MB; file 40-413 MB. The largest child is the
  clone sync's seat_sync.py (240-314 MB private and 33-133 MB of file pages, in the tick's own cgroup; sync_clone calls it
  with plain subprocess.run, not own_cgroup.run).
- STOPPED at 06:21 PST by the pipe stop order (act ct_000012, the owner's order of 6:12 AM PST through the Conductor).

## Next

- Run seat_sync (maturation_dispatch.seat_sync) through own_cgroup.run, test first, as take_clone and land_spend do.
- Read three launching ticks after b19f7c1d64 and the median wall after e9cc493097 with tick_peak_accept on Archmagi.
- Close with --live 'unit=rm-ops-watch.timer ... host=archmagi' once tick_peak_holds.json is written. rm-ops-watch.timer
  was not listed on Archmagi at 05:19 PST (list-unit-files shows rm-ops-reds and rm-deadman only): check which timer runs
  ops_watch before naming it in the promise.
