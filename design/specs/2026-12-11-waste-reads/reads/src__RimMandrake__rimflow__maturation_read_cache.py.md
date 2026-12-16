# Whole waste read: maturation_read_cache.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 164.
Read all 173 lines (5,799 bytes) at origin/main `8ecb37febdfaeb814040317d8dfc195bf6595b14` on 2026-12-16
(09:14 to 09:20 PST), by detached waste worker w6 on the Work Desktop (macOS). The owner's card order of 2026-12-16
started the work. Source SHA256: `ce4f4f2c318ad67cb7ffe1b3920c1ed70b4a74e54b3f980749aa05e811a1575b`.

## Before the read

`git pull` and `git fetch` to origin failed 3 times in a row (GitHub ssh connection reset). The clone was at
`8ecb37febd`, which was the newest commit in the Recent commits the session showed at its start. The source's newest
commit is `c4d14c02d6` (2026-12-05). The newest clean record is `OUTSIDE_REVIEWER.jsonl` with review date 2026-12-05,
written 2026-12-06T03:49Z. That date is before the 2026-12-11 rule date, so it does not settle this read. No `reads/`
report for this file existed. The queue entry is flagged, and the flag stays.

## Callers

- Timer chain (queue.json): `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py`, which calls
  `read_json` from `read_record` with no `reading()` block. With no block, the call is a direct `read_json_file`, and
  the module adds one ContextVar lookup.
- The Maturation tick: `maturation_dispatch.tick` is decorated with `@maturation_read_cache.reading()`. The status
  page `maturation_now.gather` opens its own block or nests in the tick's block. `fleet_mods.py:310` and
  `maturation_now.py:234,863` read through the block.
- `maturation_now.py:3339,3529-3554` uses `fingerprint`, `state_dir`, `load` and `save` for the phone render manifest.

## Findings

No significant finding.

- **Wasteful work: none significant.** Measured on macOS with a fake 9p mount table over a temp dir, 50 JSON files:
  - a cold run: 2 `os.stat` and 1 read for each file. The second stat is the check that the file did not change
    while it was read, which the cache needs to be correct.
  - a warm run: 1 stat, 0 reads and no write-back (the cache is not dirty).
  - a flush with 49 entries this run did not read: 1 stat for each unused entry, so that gone files are dropped
    (the promise cache-drops-gone-files).
  - `slow()` scans the parsed mount table each time it is called: 2.8 µs per call on a 40-line table (`timeit`,
    100,000 calls). It runs twice for each cached read and once for each unused entry at flush. At 5,268 entries
    (the most the page measured) that is about 15 ms for each tick, so it is polish.
  - The mount table is read once for each process (`_mounts`). Import costs 11.8 ms cumulative (`-X importtime`),
    mostly `tempfile` and `re`.
- **Growth with no bound: none.** Only slow-drive files are stored, a flush keeps at most `MAX_ENTRIES` (16,384),
  and gone files are dropped. The live cache size on Archmagi now is COULD NOT LOOK: the file is on Archmagi's
  `$RM_DISPATCHER_STATE`, which this run did not reach. The page measured 5,268 entries (37 MB) before the 2026-12-05
  change.
- **Dead code: none.** Each function has a caller. `fingerprint`, `load`, `save` and `state_dir` are used by
  `maturation_now.py`, and the import comment on `state_dir` says so. `read` with parser `spend-v1` is used at
  `maturation_now.py:863`.
- **Two deciders of one fact: polish.** `winbuild.on_windows_drive` (`realpath(path).startswith("/mnt/")`) and
  `slow()` (the mount type is 9p, v9fs or drvfs) both decide whether a path is on a Windows drive. They give different
  answers for a tmpfs under `/mnt`, such as `/mnt/wsl`. The two callers do not share a decision: `winbuild` is a build
  tool a person runs, and no record shows a wrong answer. Listed only.
- **A requirement that is gone: none.** WSL drives on Archmagi and SteveDesktop are still the deploy targets.

## Tests

`python3 src/RimMandrake/rimflow/selftest_maturation_read_cache.py`: ALL PASS before the read. Nothing changed, so
the test was not run again after. `selftest_tick_repeat_work.py` was not run, because the code did not change.

## NOT READ

- The live `/proc/mounts` on WSL: macOS has no `/proc`, so `mount_table()` returned could_not_look here. Every
  measurement above used a fake table.
- Live cache size, tick count per day, and real tick wall time on Archmagi or SteveDesktop: COULD NOT LOOK from this
  machine.
- `enomem_read.read_json`, `probe_result` and `doorbell.state_dir` are imports only. Their own reads are owed
  separately.
