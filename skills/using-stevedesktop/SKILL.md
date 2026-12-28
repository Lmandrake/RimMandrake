---
name: using-stevedesktop
description: "Use before ANY act on Guardian (the second machine; games Steve1 to Steve4) that is not a plain test-lane submit: before you move, grow, shrink, mount, delete, relocate or 'free room for' anything there (a clone, the pool, store.git, a check tree, rm.vhdx, a folder on C: or D:), before you answer a disk, room, pool or 'SHORT' alarm of Guardian (rm-pool-room, rm-ssd-check, LIVE_RESTORE_RM_POOL_ROOM), before you run a command there over ssh, and whenever a plan says 'put it on D:, it has 9 TB free'. Covers the two disks and why D: is forbidden for work, the owner's order that was broken once and undone, where room is found instead, what is Steve's and never ours to delete, and the ssh doors."
---

# Using Guardian

The machine Guardian had the old name SteveDesktop. The key `stevedesktop`, the ssh names, the folder `C:\SteveDesktop`
and the name of this skill keep the old name.

The full reference is `infrastructure/stevedesktop/RUNBOOK.md`. Read its section "~/rm and ~/rmbig live on their own disks on the NVMe"
before any act on a disk there. This skill holds the laws that an agent breaks when it has not read that section.

## Do not reconfigure Guardian's disks

Do not move, grow, shrink, split, re-mount or re-place any disk, folder tree or `.vhdx` file of Guardian, and do
not "free room" by moving work to `D:`. The layout was studied once, picked by the user, and built on 2026-12-12 and
2026-12-13. Read `design/specs/2026-12-12-machine-disk-layout/study.md` first. That study is a committed, protected
page: write no second study. A shortage of room goes to the Conductor with a measurement (§A shortage of room is
solved on the work disk). The configuration as built: `design/specs/2026-12-12-machine-disk-layout/steve_desktop_new_configuration_note.md`.

## The law of the two disks

Guardian has one fast disk and one slow disk.

| disk | what it is | room | what lives there |
|---|---|---|---|
| `C:` | the only NVMe (931 GB) | nearly full, with Steve's own files | `C:\WSL\rmssd\rm.vhdx`: an 80 GiB fixed disk, mounted in WSL at `~/rm`; `C:\WSL\rmssd\rmbig.vhdx`: a 300 GiB fixed disk, mounted at `~/rmbig` |
| `D:` | a 14 TB SATA hard disk | thousands of GB free | the WSL root volume (`D:\WSL\Ubuntu\ext4.vhdx`), the games' instance folders, backups |

- **Nothing that work reads or writes all the time goes to `D:`, to `/` or to `Z:`, unless `work_disk.py` places its
  job kind there (below).** This includes the run-clone pool (`~/rmbig/runs/clones`), `store.git`, `mirror.git`, the seat
  clones and `rm.vhdx` itself. The free room on `D:` is not an
  answer to a shortage of room.
- The reason is speed. Git on the hard disk is many times slower. Every pool clone reads `store.git` through its
  alternates, so one slow tree slows every run on the machine. A 4.7 GB tree write measured 121 s on the hard disk and
  24 s on the NVMe.
- The clones once sat on the hard disk. The owner called it "Uselessly Slow", ordered them to the NVMe (2026-11-25),
  and a later move of the pool off the NVMe had to be undone. Items:
  `RIMMANDRAKE_MOVE_STEVEDESKTOP_CLONES_TO_SSD_LINUX_DRIVE_SITS_ON_HARD_DISK`,
  `RIMMANDRAKE_RETURN_STEVEDESKTOP_POOL_TO_NVME_HE_MOVED_IT_THERE`.
- `/home/mandrake/rmbig` is a second fixed disk on the NVMe since 2026-12-12 (`C:\WSL\rmssd\rmbig.vhdx`, 300 GiB;
  RUNBOOK "~/rm and ~/rmbig live on their own disks on the NVMe"), not the hard disk. The job kinds that
  `RM_BIG_KINDS` in `testcentre_env.sh` names put their trees there (`work_disk.py`, the one decider), and Steve3's
  runner clone `~/rmbig/runner_c` lives there because `~/rm` had no room for it (2026-12-13). Steve4's `~/rmbig/runner_d`
  is there too. `store.git`, the seat
  clones and the runners of Steve1 and Steve2 stay on `~/rm`. Readings:
  `design/specs/2026-12-11-stevedesktop-two-disks/measurements.md`. Change the placement of job kinds only in
  `RM_BIG_KINDS` in `testcentre_env.sh`, never by moving a tree by hand.
- `df -h /` inside WSL shows about 900 GB free on the hard disk, and the hard disk is no room for work.
- Check where a path is: `findmnt -T <path>` names the `rmssd` disk for everything under `~/rm`.

## A shortage of room is solved on the work disk

When `rm-pool-room` reads SHORT, or a clone is refused:

1. Read the reading: `~/.local/state/rm-ssd/pool_room.json` (free GB, each clone and its size, how many runs fit).
2. Look for dead weight on the work disk first:
   - a clone in `~/rmbig/runs/clones` whose item is closed or whose run ended days ago;
   - a folder in `~/rmbig/scratch` or `~/rm/scratch` of a run that failed to launch;
   - a kept check tree in `~/rmbig/treecheck-kept` that the settings do not ask for: `rm-treecheck-text`, or a
     `rm-treecheck-kept-<n>` with n at or above `RM_TREECHECK_SLOTS` in `testcentre_env.sh`;
   - `store.git` that wants a repack (`git -C ~/rm/store.git repack -a -d --keep-unreachable`).
3. Remove dead weight through the tool that owns it (the scratch reaper, the clone return). These tools bundle
   unlanded work first. Do not `rm -rf` a clone.
4. If the disk is still short, read `design/specs/2026-12-02-stevedesktop-work-disk-room/plan.md`. That plan measured that ten
   full clones do not fit on this NVMe. The two ways out are the owner's: a second NVMe disk (a money spend), or a lift
   of his order for one named tree. Bring him that, with the measurement. Do not choose `D:` for him.

Never delete or re-seed `store.git` without a `git repack -a -d` in each borrower first (the RUNBOOK says why).

## What is Steve's

`C:` is full of Steve's own files (his OneDrive, his old RimWorld saves). None of that is ours to delete, move or
compress. Ours on `C:` is only `C:\WSL\rmssd\` and `C:\SteveDesktop\`. The check `verify` fails under 20 GB free on
`C:`, so do not grow `rm.vhdx` into the last margin.

## Reaching the machine

- `ssh stevedesktop-wsl '<command>'` lands in WSL (bash). Use this door for Linux commands.
- `ssh stevedesktop '<command>'` lands in Windows PowerShell. Linux commands fail there, and nested quotes break. To run
  several Linux lines through this door, send them on stdin:
  `printf '%s\n' 'cmd one' 'cmd two' | ssh stevedesktop 'wsl -e bash -l -s'`.
- The SSH session has no Windows administrator right. The RUNBOOK names the one elevated route.
- An unmount of `~/rm`, a `wsl --shutdown` or a reboot ends every run on the machine. Read
  `detached_helper.py status` there first, and act only when no run holds the machine.
- Test work goes through the test lane (`testq submit`), not through a hand at ssh.

## Live tests and offline tests run here differ from Archmagi

- Guardian's WSL .NET SDK (`~/.dotnet/dotnet`, present from 2026-12-14) has no libicu and dies before any build
  (FailFast in GlobalizationMode). A selftest that runs it must set `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`, or its
  red is the machine, not the code (`selftest_world_tile_import.py`). Before the SDK was there, selftests that compile
  shipped C# through WSL dotnet (`selftest_route_permission_runtime`, `selftest_scrub_ecology_kernel`,
  `selftest_range_maps` `t_inactive_maps_keep_needs`) failed FileNotFoundError: read such a red as a gap of the machine
  until the same test fails on Archmagi or through `winbuild.py`.
- The decompiled RimWorld source (`/mnt/d/ClaudeWork/build/rimworld-source`) exists only on Archmagi. Offline tests that
  read it (three LeaningScrub tests: T_NATIVE_HATCHER_PROGRESS, T_RIPPLE_TARGETING, T_HOME_WALK_NATIVE) read FAIL here
  for that gap.
- `maturation.py certificate <Mod> --run` here rebuilds mod DLLs with different bytes from the same sources (only the
  srchash dll line changes). Restore the committed DLL and `.srchash` before you commit.
- A Steve game can stand on another mod's list that an earlier lane job left (Steve2: 37 mods without
  ExplosiveKnockback; `scene.open` refused MOD_NOT_LOADED). Before the first scene, read the list
  (`testq/tier_load.py check --tier <tier>`); if it is wrong, stop the game, run `modset_builder.py --tier <tier>
  --apply` and relaunch. Another run's landing on origin/main can also change a listed mod's DLL during a visit (`scene.py` refused WRONG_BUILD), and
  `maturation.py game-repair` redeploys it.
