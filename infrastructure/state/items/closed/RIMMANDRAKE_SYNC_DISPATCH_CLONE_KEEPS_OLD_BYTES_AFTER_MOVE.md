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

## What is known since (2026-12-14 5:46 AM PST)
- It repeats at every move. At 5:44 AM, 8 files in Archmagi's dispatch clone held old committed bytes under a newer
  index: `job_result.py` (bytes of `39f136de9c`, mtime 00:27), `walk_look.py` and `selftest_walk_look.py` (05:02),
  `selftest_job_result.py` (03:53), `selftest_accept_job_result.py`, `selftest_accept_records_stand_alone.py`,
  `run_alive.py` and `selftest_run_alive.py`. Each had been written by a hand outside git with the bytes HEAD then held.
  The 05:30 write of `run_alive.py` was this run's own restore (`git show HEAD:p > tmp; mv tmp p`), and the next move
  left it at that version.
- A git fact, reproduced in a scratch repo: after a file is rewritten with its own committed bytes (new inode and mtime,
  no `update-index --refresh`), `git read-tree -m -u <head> <target>` refuses: `Entry 'f' not uptodate. Cannot merge.`;
  a following `git reset --mixed --no-refresh <target>` then moves the index past the file and leaves the old bytes,
  which is this clone's state. `seat_sync._reset_worktree_moved` runs exactly that pair whenever a move carries a
  path (a dispatch clone always carries a ledger shard: "1 carried past git" at every move). In `seat_sync` a
  `read-tree` refusal raises, so the code path that lets HEAD move after it is not yet found.
- A writer inside the dispatch clone: `outside_review_lander.py` defaults its root to its own repo (`REPO`, the
  dispatch clone that runs its timer) and writes the reviewer's files there before it publishes. The outside reviewer's
  `a709bb7b37` (05:37:29) matches `selftest_run_alive.py` written in the dispatch clone at 05:36:16.
- Every stale file equalled a committed blob. All were backed up to
  `D:\ClaudeWork\backups\dispatch_stale_files_20261214T054634\` (`<path>.<sha>`) and restored with
  `git checkout HEAD -- <paths>` and `git update-index -q --refresh` at 5:46 AM.

- The restore did not hold. At 05:47:04, one minute after it, all 7 files were written again in the same second
  (new inodes) with the same old committed bytes, and read `M` under HEAD `7a689713ea` at 5:52 AM. One writer acts on
  all of them at once, so a single file's hand edit is not the cause. In that minute the journal shows `seat_sync.py`
  and `land.sh` started from `/home/mandrake/rm/treecheck-kept/rm-treecheck-refresh/` (a kept tree whose code may be
  older than origin) against `/home/mandrake/rm/dispatch`. `seat_sync`'s rollback branch (`read-tree -m -u target
  rollback_tree`, after a refused `reset --mixed`) writes a pre-move tree's bytes for every moved path: a candidate for
  the one-second rewrite. No restore was tried again: it would be undone the same way.

## Candidate fixes to test
- `git update-index -q --refresh` before `read-tree -m -u` in `seat_sync._reset_worktree_moved` (it writes no content;
  the stat check then compares bytes).
- The outside-review lander lands from a clone of its own, never the dispatch clone.

## Acceptance test
A selftest in `src/RimMandrake/Utils/selftest_seat_sync.py` (or the dispatch sync's own) that moves a clone past a
commit that changes a clean file, with the move's carry path active (a dirty shard in the same move, as a dispatch
clone always has), and reads the file's bytes equal to upstream's after the move. Watch it fail on the base before the
fix, once the cause is found.
