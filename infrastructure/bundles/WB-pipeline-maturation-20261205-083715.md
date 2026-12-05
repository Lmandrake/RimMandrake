# Work bundle WB-pipeline-maturation-20261205-083715 (pipeline:maturation)

State: five causes fixed offline and published; live reading of three launching ticks owed. 1 member, 1 kept.

- `RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG`: kept (tick_peak_accept.py exits 1 on Archmagi at
  12:56 AM PST 2026-12-05: launching ticks of 2026-12-04 at 6:38, 7:28 and 8:11 PM PST at 1024 MB; quiet tick 12:40 AM
  at 1000 MB). Measured on Archmagi (cgroup sampler, fd trace, tracemalloc dry ticks): the tick's own anon is about
  450 MB; the peak swings on page cache and on children that are not the tick's work. Three causes fixed, tests red
  first:
  - the read cache held parsed copies of 2,292 ext4 files (31 of 37 MB): it now keeps only Windows-drive files and
    drops gone files (2413e4c06e; steady-state dry tick traced peak 432 -> 376 MB, held at flush 129 -> 62 MB);
  - restore_stale ran a 237 MB `git log` plus one `rev-parse` per commit per dirty file in the tick's cgroup: one
    `git log --raw` through own_cgroup.run (2413e4c06e);
  - restore_stale undid the verified pointer's overlay (13-18 paths) each tick: it now leaves
    verified_pointer.laid_paths (3a88107e2f).
  - build_id hashed 1,835 mod files (452 MB) each tick: it reads a file again only when its stat stamp moved
    (b1e8db5156; fresh-reader test repair e20399834d). After it, quiet ticks peaked 427-652 MB.
  - launching ticks (3:00 and 4:00 AM PST, both 1024 MB) held `ledger_lint.py --rev` (333-382 MB, from
    ingest.lint_refusal) and `detached_helper.py launch` (318-382 MB, from launch_mod / launch_brief) beside the
    tick's own 380-480 MB: both run through own_cgroup.run (92c7ba70df; test red 3 of 54 first). Fresh read: my
    change passed; the reader fixed an unrelated ingest.py fault (f150497333, repeated lane stops), file flagged.
  Fresh read of 3a88107e2f: repaired by the reader in c4d14c02d6 (Unicode mount paths, two test gaps); file flagged.
  Pages: design/specs/2026-12-05-read-cache-slow-drive-only/boundary.md, design/specs/2026-11-26-tick-clone-sync/boundary.md,
  design/specs/2026-12-05-build-id-reads-once/boundary.md, design/specs/2026-11-24-tick-children-own-cgroup/boundary.md.

Live reading (Archmagi): the fix is in ~/rm/dispatch's live code since 4:16 AM PST 2026-12-05; to 6:16 AM, 117 ticks
ran on it, all quiet, peak at most 626 MB, and no tick launched. tick_peak_accept.py still exits 1 on the 3:00 and
4:02 AM launching ticks, which ran the old code. Watcher: /mnt/d/ClaudeWork/scratch/tickmem4/tickwatch.py on Archmagi
(launching ticks that started after the stamp in fix_live_92c7ba70df.txt).

Next: the live tick runs the last-verified pointer's code; once the pointer holds 92c7ba70df, read
three launching ticks with tick_peak_accept.py on Archmagi. Instrument: rm-tickmem-sampler.service on Archmagi (until
about 9 AM PST 2026-12-06) writes /mnt/d/ClaudeWork/scratch/tickmem4/live.jsonl (per tick: peak, anon, file, children;
a timeline for a tick at 850 MB or more). Close with --live 'unit=rm-metronome.timer
reading=/mnt/d/ClaudeWork/rimmandrake/ops_watch/tick_peak_holds.json max_age=2h host=archmagi'.
