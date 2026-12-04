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
