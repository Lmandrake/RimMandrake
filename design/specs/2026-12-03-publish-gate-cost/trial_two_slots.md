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
