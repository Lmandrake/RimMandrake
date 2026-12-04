# The two-slot trial on SteveDesktop, with the check trees on the 1 TB disk

Item `RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT` (plan `03-merged.md` part 1, A1). The Conductor's order of
2026-12-03 on the owner's words "this must never happen again. It's not even CPU bound".

## Before (measured 2026-12-03 5:49 PM PST)

- Settings: `RM_TREECHECK_SLOTS=1`, `PUBLISH_TEXT_IN_SLOT=1`, no `PUBLISH_KEPT_ROOT` (`infrastructure/stevedesktop/testcentre_env.sh`).
- Disks: `/` (1 TB, /dev/sdd) 921 GB free; `/home/mandrake/rm` (80 GB, /dev/sde) 12 GB free.
- Gate: one wide publish held `slot.0` (pid 1682470); six publishes waited in `/home/mandrake/rm/.treecheck-slots/queue`,
  the oldest since 4:17 PM PST. Every one of the seven processes carries `RM_TREECHECK_SLOTS=1` (`/proc/<pid>/environ`).
- Door record (`/mnt/d/ClaudeWork/logs/rimmandrake/publish_door.jsonl`, `door_stats.py` below), 11:45 AM to 5:48 PM
  PST: 23 wide publishes ended, 19 of them PUBLISHED: 3.13 finished wide publishes an hour. Their wait for a slot:
  median 5103 s, max 7348 s.
- Pressure (`/proc/pressure`, 5:46 PM PST): cpu some avg300 2.44; memory some avg300 0.00; io some avg300 5.55, full
  avg300 4.37. Load 11.5 on 18 cores. Memory 54 of 62 GiB available.

## The move of the trees, proved (6:49 PM to 8:25 PM PST)

- The disposable publish of this page (`0800cecbb8`, with `PUBLISH_KEPT_ROOT=/home/mandrake/rm-trees/treecheck-kept`)
  made, at its turn: `/home/mandrake/rm-trees/treecheck-kept/rm-treecheck-kept-0` (5.4 GB, 5693 MB written in 72.8 s)
  and its `.lock`. Its red re-run made a fresh base tree in the clone's git dir on the 80 GB volume (5693 MB), and its
  door checks' fixtures made `rm-treecheck-text`, `rm-treecheck-refresh` and three `.lock` files in the same folder
  (256 KB trees of a temp repo): the explicit `PUBLISH_KEPT_ROOT` reached every check of the publish.
- So the machine's setting is its own name, `RM_TREECHECK_KEPT_ROOT`: it serves only the clones under the machine's own
  `RM_ROOT`, and a fresh tree goes to `<that root>/fresh` (`f6b6c99df1`; page
  `design/specs/2026-11-25-treecheck-kept-tree/boundary.md`). The first landing of that change was refused at the door
  because a fixture that patches `publish.RM_ROOT` still reached the folder and took `rm-treecheck-kept-1`; the guard
  `MACHINE_RM_ROOT` closed it in the same landing.
- One slot gate: the gate and its locks stay at `/home/mandrake/rm/.treecheck-slots` whatever the kept root. At 7:24 PM
  PST a publish with `RM_TREECHECK_SLOTS=2` took `slot.1` after 0 s while five publishes with `RM_TREECHECK_SLOTS=1` (read
  in `/proc/<pid>/environ`) waited and one held `slot.0` (`lslocks`): at most two slots held, the old waiters kept
  `slot.0` in their order (promise `a-wider-waiter-takes-a-slot-no-earlier-waiter-can-take`). Before that change such a
  publish waited behind all of them: the proof publish waited 3548 s.
- Setting live at 8:25 PM PST: `testcentre_env.sh` in `/home/mandrake/rm/runner` at `f6b6c99df1`; every new shell and
  every unit launched from one carries `RM_TREECHECK_SLOTS=2` and `RM_TREECHECK_KEPT_ROOT`
  (`detached_helper.MACHINE_ENV`). A publish already running keeps the count it started with.

## After (8:25 PM to 9:34 PM PST)

- Door record, `door_stats.py 2026-12-04T04:25:00+00:00` (1.15 h): 9 wide publishes ended, 7 of them PUBLISHED:
  6.06 finished wide publishes an hour, against 3.13 before. The sample is small, and 3 of the 7 are this trial's own
  publishes (`ee671a9bd0`, `d5cf7befbe`, `70786ecfb2`). Without them, 4 in 1.15 h, 3.5 an hour.
- Slot wait: every publish that started with two slots waited 0 s for its tree slot (the three above). The
  wide waits of the window (median 3981 s, max 6817 s) are publishes that started with one slot before 8:25 PM and keep
  that count.
- The paired run (8:53 PM to 9:07 PM): publish A with two slots took 698 s in total; publish B with three slots (route 1
  of `recovery_route.md`) took 848 s. Each waited 0 s for its tree slot. Three tree slots were held at once in 22 of 29
  samples (one old publish on the 80 GB volume, A and B on the 1 TB disk). A's six checks waited 1954 s in sum for
  check slots, under the load cap.
- Pressure during the paired run: load 30.6 on 18 cores; io some avg10 74, cpu some avg10 4.5. At 9:34 PM PST: io some
  avg300 7.71, full avg300 4.79 (5.55 and 4.37 before); cpu some avg300 3.90 (2.44 before); memory some avg300 2.09
  (0.00 before); load 22.8.
- Decision: the machine stays at two slots. Finished work rose with two slots. A third slot did not shorten a publish
  (848 s against 698 s), and the next limit is the disk and the load cap on check slots, not the processors. The
  load cap reads the I/O wait as load. Ticket `RIMMANDRAKE_BOUND_DOOR_CHECKS_BY_CGROUP_NOT_LOAD_AVERAGE` replaces it.
- Old trees on the 80 GB volume: `rm-treecheck-text` is gone. `/home/mandrake/rm/treecheck-kept/rm-treecheck-kept-0`
  (5.4 GB) is still held by a publish that started with one slot (pid 2908216, `lslocks`). It is removed when that publish
  lets go of its lock (below). Free at 9:34 PM PST: `/` 904 GB; `/home/mandrake/rm` 21 GB.
- The first removal (9:43 PM PST) was undone at 9:47 PM PST: a helper run launched before the change still starts its
  publishes with `RM_TREECHECK_SLOTS=1` and no `RM_TREECHECK_KEPT_ROOT` (its unit's environment), and such a publish
  makes the tree there again. At 10:08 PM PST four runs carried the old settings. So the transient unit
  `rm-old-trees-remove.service` on SteveDesktop waits until no process with the old settings is alive, then removes each
  `rm-treecheck-*` tree in `/home/mandrake/rm/treecheck-kept` under its lock (`journalctl --user -u rm-old-trees-remove`).
