# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261214-031848

State: done. 2 members, both ALREADY FIXED and closed with their fixing commits; no code changed in this run.

- `OPS_DISK_DRAIN_XPPR_XYMP` (DISK_LOW on Archmagi /, 207.5 GB at filing, line 210): ALREADY FIXED by 397ab305cc
  (landed 2026-12-14T02:59Z: the hourly return sweep returns an ended job's kept clone; 18 Codex clones, ~50 GB).
  Reading: ops_watch "cleared at 2026-12-14T03:45:07Z (disk.root_free_gb now 290.1)"; closed at 397ab305cc with --live unit=rm-clone-return.timer.
  Ring class true-reading. Remainder: the direct line RIMMANDRAKE_WIN_DISK_ROOM_ON_ARCHMAGI_FLOOR_HIT_ALL_DAY
  (measure each large folder, bound its growth) stays open; its launch has no running unit now.
- `RIMMANDRAKE_FIX_TIP_CHECK_RED_D4AE0BB4` (selftest_range_maps red at e8df7804e77d): ALREADY FIXED by 2e379520bf.
  Green on origin/main 8ef694cfbc; with 2e379520bf reverted in the working tree the same case reads red with the
  filed failure (log /mnt/d/ClaudeWork/rimmandrake/scratch_rangemaps_red.log).

Next: nothing in this bundle.
