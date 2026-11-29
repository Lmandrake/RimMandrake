# WB-machine-SteveDesktop-20261129-134112

Members: RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS (1).

- Step A: 1 keep.
- Step B: shaped with 2 cmd parts: `pool_margin_check.py margin --min 100` and `pool_margin_check.py run-after --since
  2026-11-29T14:00:00Z` (infrastructure/stevedesktop/rm_ssd/pool_margin_check.py). Both were seen FAIL first (margin 4.23).
- Step C, done: SteveDesktop's ~/rm/runs/clones is a bind mount of /home/mandrake/rm-pool/clones on / since 06:42 PST
  2026-11-29 (pool_on_root.sh; RUNBOOK "The run-clone pool lives on /"). The global 210 GB floor applies there
  (testcentre_env.sh sets no RM_POOL_FLOOR_GB). Part 1 HOLDS: margin_gb 779.41. Commits d27413a1c1, a9ecae1566,
  454f5f55f5. Fresh readers filed: RIMMANDRAKE_READ_FIX_D27413A1C1_WITH_FRESH_EYES, RIMMANDRAKE_READ_FIX_454F5F55F5_WITH_FRESH_EYES.
- Left: part 2 (a run launched on SteveDesktop after the move ends success). No run can start: Archmagi's pipeline is
  paused for all work by his order of about 6:35 AM PST 2026-11-29. The item waits on that pause; the list_effect tick
  closes it when both parts hold.
