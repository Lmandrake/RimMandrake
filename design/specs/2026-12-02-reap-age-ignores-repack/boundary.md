# BOUNDARY: a repack of a clone's object store does not make the clone young, Design Version 0.1.0

Code: the age reading of `Tree` in `src/RimMandrake/Utils/scratch_reap.py` (the sets `reads` and `upkeep`). Item:
`RIMMANDRAKE_GROW_STEVEDESKTOP_WORK_DISK_POOL_REFUSES_NEW_CLONES`, written Wed 2026-12-02. Each promise has a check of
its name in `src/RimMandrake/Utils/selftest_scratch_reap_repack_age.py`.

## Why

- On SteveDesktop, `rm-pool-room.service` runs `scratch_clone.py dedupe` each hour. Dedupe runs
  `git repack -a -d -l` in every borrower, the Codex job clones under `~/rm/scratch` included. The repack rewrites
  `.git/objects/pack/*`, `.git/objects/info/packs` and `.git/info/refs`, even when it frees nothing.
- The reaper read the newest stamp anywhere in a clone as its age. So on 2026-12-02 it read each of six job clones of
  2026-12-01 (about 9 GB) as 0.5 h old, every hour, and the 24 h TTL never came. The pool then refused new clones for
  lack of disk.

## ACCEPTS (the only inputs this is built for)

- **a-clone.** A dir with a `.git` dir. The rule names the clone's own `.git/objects` and `.git/info`, never those of a
  tree nested inside it.

## DOES NOT SURVIVE (not promised)

- **work-that-writes-only-objects.** A process that only writes objects (`git hash-object -w`, `git add` with no edit
  of a tracked file) and nothing else does not make the clone young. A live process in the clone still holds the clone
  (the /proc scan), so such a process is never reaped while it runs.
- **a-hand-edit-of-info.** An edit of `.git/info/exclude` or `.git/info/sparse-checkout` alone does not make the clone
  young.

## PROMISES (each one is owed a test of the same name)

- **a-repack-is-not-work.** A clone aged a day still reads old after `git repack -a -d -l` and `git update-server-info`.
- **a-commit-is-work.** A commit in the clone makes the clone young.
- **an-edit-is-work.** An edit of a file in the work tree makes the clone young.
- **a-fetch-is-work.** A `git fetch` into the clone makes the clone young.

## The danger the limits guard

- No new limit. The 24 h TTL is unchanged; this page moves only what the TTL is measured from.

## Offline simulation: yes

- The test builds a real clone with `--shared` alternates and runs the real git commands that dedupe, a commit, an
  edit and a fetch run. Only the stamps are set by hand (`os.utime`), with `CTIME_COUNTS` off, as in the other reaper
  tests.
