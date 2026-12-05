# The maturation read cache keeps only slow-drive files

Code: `src/RimMandrake/rimflow/maturation_read_cache.py`. Tests: `src/RimMandrake/rimflow/selftest_maturation_read_cache.py`
(class guard and promises), and `src/RimMandrake/Utils/selftest_tick_repeat_work.py` (the tick and the page give the same
output with and without the cache). Item: `RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG`.

The Maturation Pipeline tick and its status page share one cache of parsed file reads,
`$RM_DISPATCHER_STATE/maturation-file-reads-v1.json` (on Archmagi, a file on the Windows drive). The cache saves the
small-file reads on `/mnt/d` that the slow-actions census measured (`design/specs/2026-11-26-slow-actions/one_page.md`).

Before this page the cache stored every file that the tick or the page read through it, on any drive. On Archmagi at
1:30 AM PST 2026-12-05 it held 5,268 entries (37 MB): 2,292 of them (31 MB) were parsed copies of ext4 files, mostly
the test tables of helper and tree-check clones, and 556 of those files were gone. Each tick loaded the whole file and
held it until its end (82 MB of a dry tick's 432 MB traced peak), and wrote it back to the Windows drive.

## What it accepts

- A path and a parser name from its callers (`read`, `read_json`), inside or outside a `reading()` block.
- The mount table at `/proc/mounts`. A table that cannot be read is no table.

## Failures it does not survive

- None of its own: the cache is optional. A cache file that cannot be read or written leaves every read uncached.

## Promises

- **cache-holds-no-fast-drive-file.** A read of a file that is not on a slow drive is not stored. The cache file's
  size does not grow with the number of such files: 10 files and 100 files leave the same cache.
- **cache-reuses-slow-drive-reads.** In a later `reading()`, an unchanged file on a slow drive is not opened again,
  and its value equals the file.
- **cache-drops-gone-files.** When the cache is written, an entry that this run did not read and whose file is gone
  is not written back.
- **slow-reads-the-mount-table.** `slow(path)` is True when the longest mount point that holds the path is a 9p, v9fs
  or drvfs mount (a Windows drive under WSL), and False for any other type. An unreadable mount table gives False.

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
