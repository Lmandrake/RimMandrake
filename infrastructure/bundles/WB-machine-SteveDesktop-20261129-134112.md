# WB-machine-SteveDesktop-20261129-134112

Members: RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS (1).

- Step A: 1 keep.
- Step B: shaped with 2 cmd parts: `pool_margin_check.py margin --min 100` and `pool_margin_check.py run-after --since
  2026-11-29T14:00:00Z` (infrastructure/stevedesktop/rm_ssd/pool_margin_check.py). Both were seen FAIL first (margin 4.23).
- Step C, undone: the move of the pool onto / (commits d27413a1c1, a9ecae1566, 454f5f55f5) reversed the owner's order of
  2026-11-25 that the clones stay on the NVMe disk. Item RIMMANDRAKE_RETURN_STEVEDESKTOP_POOL_TO_NVME_HE_MOVED_IT_THERE
  put the pool back on the NVMe ~/rm disk with the 12 GB floor on 2026-11-29 (RUNBOOK "Rule: the clones stay on this
  disk"). Part 1 (margin 100 GB) cannot hold on the 80 GiB disk; the Conductor decides how the disk gets room.
- Left: part 2 (a run launched on SteveDesktop ends success, in a clone on the NVMe pool). No run can start: Archmagi's pipeline is
  paused for all work by his order of about 6:35 AM PST 2026-11-29. The item waits on that pause; the list_effect tick
  closes it when both parts hold.
