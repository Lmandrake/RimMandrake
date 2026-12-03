# Plan: room for ten 6 GB clones on SteveDesktop's work disk (not built)

Item: `RIMMANDRAKE_GROW_STEVEDESKTOP_WORK_DISK_POOL_REFUSES_NEW_CLONES`, part 2. Written Wed 2026-12-02, 8 PM PST.
This page is a plan. Nothing on it is built. The Conductor decides the next step.

## The target

The work disk holds the fixed trees, ten clones of 6 GB (a full mod clone measured 5.9 GB) and the 12 GB pool floor.

## Measured 2026-12-02, 7:55 PM to 8:00 PM PST

- The work disk is `C:\WSL\rmssd\rm.vhdx`, a fixed VHDX of 85,903,540,224 bytes (80 GiB). In WSL it is `/dev/sde`,
  79 GB, at `/home/mandrake/rm`.
- The fixed trees use 36 GB: `store.git` 13, `runner` 6.2, `runner_b` 5.4, `bench` 5.4, `treecheck-kept` 5.3 (one tree),
  `door-reads`, `mirror.git`, `backups`, `pydeps` and `list_briefs` 0.7.
- So the target needs 36 + 10 x 6 + 12 = 108 GB. The disk is short by about 29 GB.
- Windows drives (`Get-Partition`, `Get-PhysicalDisk`):
  - `C:` is the only NVMe disk (KINGSTON SNV3S1000G, 931 GB), with 33 GB free. Steve's own files fill it, and none of
    them are ours to delete (RUNBOOK §~/rm lives on its own disk on the NVMe).
  - `D:` is the 14 TB SATA hard disk, with 9,750 GB free.
  - `Z:` is `\\wsl.localhost\Ubuntu`, the WSL root volume. That volume is `D:\WSL\Ubuntu\ext4.vhdx`, on the hard disk.
    The 973 GB that `Z:` shows free is room on the hard disk.
- The owner's order of 2026-11-25 keeps the pool, the seat and lane clones, `store.git` and the kept check trees on the
  NVMe disk ("It is Uselessly Slow otherwise"). Nothing moves a clone to `/`, `D:` or `Z:`.
- The SSH session on SteveDesktop has no Windows administrator right (`net session` fails). The task `\RM SSD Attach`
  runs `C:\SteveDesktop\rm_ssd_attach.ps1` at the highest level. Authenticated Users may modify that script, so an
  agent can run an administrator step through it without a hand at the keyboard. This route is not yet tried.
- `RUNBOOK.md` makes `verify` FAIL below 20 GB free on `C:`.

## Candidates

- **Grow `rm.vhdx` on `C:`.** The most it can grow while `C:` keeps 20 GB free is about 13 GB, to about 93 GiB. That
  holds 7 full clones (93 - 36 - 12 = 45 GB), not 10. It needs: no live run on SteveDesktop; `~/rm` unmounted
  (`rm-ssd-mount.service` stopped); `wsl --unmount` of the disk; `diskpart` `expand vdisk maximum=<MB>` through the
  elevated task; the task's attach again; `resize2fs /dev/sde` in WSL. WSL itself stays up, so the SSH route stays.
  Can lose: `C:` falls to 20 GB free and Steve's own files grow into the rest; a failed expand can leave the VHDX
  unreadable, so back up `~/rm` to `D:` first (62 GB, room there).
- **Move `treecheck-kept` or `store.git` off the NVMe.** The only other disk is the hard disk. The owner's order of
  2026-11-25 forbids it. Every git command in every pool clone reads `store.git` through its alternates, so the
  slowdown would reach every run.
- **A second pool root.** The only other disk is the hard disk. The same order forbids it.
- **A second or larger NVMe disk.** This reaches the target with room to spare (a 1 TB NVMe gives a 300 GB work disk
  and leaves `C:` alone). It is a money spend, one of the owner's five acts. A free M.2 slot on SteveDesktop is
  unmeasured.

## Recommendation

- The 10 x 6 GB target cannot be reached on the NVMe that SteveDesktop has today without an owner act. Ask him for
  one of the two: a second NVMe disk (a money spend), or a lift of the 2026-11-25 order for one named tree.
- Until then, the pool's real need is smaller: a helper's slim clone is about 1.5 GB, and only mod runs take a full
  clone (`detached_helper.clone_full`). Today's 79 GB holds the six `ticket_lane.steve_slots` runs when at most two
  of them are full mod runs (36 + 2 x 6 + 4 x 1.5 + 12 = 66 GB), with 13 GB left for Codex job clones of 1.6 GB, as
  long as the reaper keeps up. The reaper gap that
  caused today's refusals is fixed (page `design/specs/2026-12-02-reap-age-ignores-repack/boundary.md`).
- Do not grow `rm.vhdx` on `C:` for 13 GB. The gain is 2 full clones, and it uses the last margin of a disk that
  belongs to Steve.

## The one unknown

Whether the owner will buy a second NVMe disk for SteveDesktop, or lift the 2026-11-25 order for one tree. An agent
cannot answer this.
