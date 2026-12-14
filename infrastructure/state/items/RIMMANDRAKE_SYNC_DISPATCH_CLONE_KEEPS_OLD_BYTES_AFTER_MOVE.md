# RIMMANDRAKE_SYNC_DISPATCH_CLONE_KEEPS_OLD_BYTES_AFTER_MOVE

## The fault
Archmagi's dispatch clone (`~/rm/dispatch`, the clone that every timer runs from) moved its HEAD past a change and kept
the file bytes from before the change. The timers then ran the old code while `git log` read the new code.

Evidence (read 2026-12-14 5:28 AM PST, Archmagi):
- `run_alive.py` and `selftest_run_alive.py` were `M` against HEAD `1f9be3dcf6`, which holds `d40e35531a` and
  `d80494afcd` (the lane relay).
- The worktree bytes of `run_alive.py` were blob `d1b74e26f6`, the blob at `efd5f5abfc`, origin's text just before
  `d40e35531a`; mtime 2026-12-14 04:47:03 PST, before the change landed (05:21:56). The bytes of `selftest_run_alive.py`
  were blob `b108247078`, the blob at `d836734f07`; mtime 05:14:16.
- The index held the new blobs (`git diff --cached` was empty): the move set the index and did not write the files.
- The rm-run-alive journal at 05:22:57 read `SYNCED d80494afc -> 3a0ace6eb (0 dirty file(s) merged in place, 1 carried
  past git; 1044 older set(s) of parked originals still in /home/mandrake/rm/dispatch/.git/rm-dirty-parked ...)`.
- `src/RimMandrake/Utils/selftest_weekly_reds.py` read `M` in the same clone at the same time (not examined).
- The live harm: `run_alive.py beat --dry` raised `TypeError: relay_host_ends() got an unexpected keyword argument
  'dry'` on the bytes on disk, so Archmagi's timer did not relay SteveDesktop's lane hangs.

The two files were backed up to `D:\ClaudeWork\backups\dispatch_stale_run_alive_20261214T053012\` and given HEAD's
bytes (both old texts are in history), so the relay runs. The parked originals in `.git/rm-dirty-parked` are untouched.

## What is not known
Which writer left a file with old bytes under a moved index. `seat_sync.dirty_merges` takes an item as "already
upstream's bytes: only the index moves" when `hash-object` of the file equals upstream's blob; `git diff --name-only HEAD`
does not list a stat-only change (measured in a scratch repo). Neither explains it from the code alone. Candidates to
test: a `_carry`/`_uncarry` swap (`renameat2` exchange keeps the old inode and its mtime) that puts a parked original
back after the reset; a second writer that syncs the same clone at the same moment (two `SYNCED` lines within 62 s:
05:21:55 and 05:22:56/57).

## Acceptance test
A selftest in `src/RimMandrake/Utils/selftest_seat_sync.py` (or the dispatch sync's own) that moves a clone past a
commit that changes a clean file, with the move's carry path active (a dirty shard in the same move, as a dispatch
clone always has), and reads the file's bytes equal to upstream's after the move. Watch it fail on the base before the
fix, once the cause is found.
