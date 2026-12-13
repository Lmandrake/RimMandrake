# BOUNDARY: a mount root's lost+found does not globally hold the scratch reaper, Design Version 0.1.0

Code: `Borrows._harmless` in `src/RimMandrake/Utils/scratch_reap.py`. Item:
`RIMMANDRAKE_RUN_SCRATCH_REAPER_ON_STEVEDESKTOP_BY_TIMER_DISK_FILLED`, written Sun 2026-12-13. Each promise has a check
of its name in `src/RimMandrake/Utils/selftest_scratch_reap_mount_lost_found.py`.

## Why

- On 2026-12-12 at 23:08 PST, SteveDesktop mounted a 300 GB ext4 volume (`rmbig.vhdx`) at `/home/mandrake/rmbig`, inside
  `SCRATCH_REAP_SCAN=%h:/tmp`. `mkfs.ext4` creates `/home/mandrake/rmbig/lost+found` owned by `root:root` mode `0700`.
- `Borrows._walk` hit `Permission denied` on `/home/mandrake/rmbig/lost+found`. `Borrows._harmless` treated every
  foreign-owned directory inside a non-`/tmp` scan root as a global hold. That held every deletion and prevented
  `last_ok_run.json` from refreshing, tripping `rm-deadman` after 3 hours even though `rm-scratch-reap.timer` kept firing
  every hour.

## ACCEPTS (the only inputs this is built for)

- **a-mount-lost-and-found.** A `Permission denied` error on a directory named `lost+found`, owned by `uid 0` (root),
  whose immediate parent is a filesystem mount point (`os.path.ismount(rp.parent)`).

## DOES NOT SURVIVE (not promised)

- **a-non-root-lost-and-found.** A `lost+found` directory owned by a non-root user (including the reaper's own user
  outside `/tmp` and reap roots) stays a global hold.
- **a-nested-lost-and-found.** A `lost+found` directory whose parent is not a filesystem mount point stays a global hold.

## PROMISES (each one is owed a test of the same name)

- **mount-root-lost-and-found-is-harmless.** A root-owned `lost+found` directory directly under a mounted volume inside
  `SCRATCH_REAP_SCAN` is recorded in `Borrows.blind`, leaves `Borrows.hold` empty, and allows `last_ok_run.json` to
  refresh.
- **non-mount-lost-and-found-stays-a-hold.** A root-owned `lost+found` directory inside `SCRATCH_REAP_SCAN` whose parent
  is not a mount point stays in `Borrows.hold`.
- **foreign-non-lost-and-found-at-mount-stays-a-hold.** A root-owned directory with another name directly under a mounted
  volume inside `SCRATCH_REAP_SCAN` stays a hold.
- **own-unreadable-lost-and-found-stays-a-hold.** A same-uid unreadable `lost+found` directory outside `/tmp` and reap
  roots stays a hold even under a mounted volume.
- **non-dir-lost-and-found-at-mount-stays-a-hold.** A root-owned symlink named `lost+found` directly under a mounted
  volume stays a hold.

## The danger the limits guard

- No new limit. Unreadable directories inside `SCRATCH_REAP_SCAN` continue to raise a global hold so no hidden git
  borrower can be missed; only a filesystem mount point's own root-owned `lost+found` directory, which our non-root git
  processes cannot write into, is classified as harmless blind state.

## Offline simulation: yes

- The test creates a real unreadable directory tree under `$XDG_CACHE_HOME` (outside `/tmp` and reap roots), triggers a
  real `PermissionError` in `Borrows._walk` via `chmod 0`, and simulates root ownership and mount-point status on
  `os.lstat` and `os.path.ismount` (real mounts require root).
