# Archmagi Windows drive read measurements

## Baseline on 2026-12-02 PST

- The 8:35 PM incident reading recorded 78 order-4 allocation reports in 24 hours, 11 in the
  7 PM hour and 11 user-journal ENOMEM errors in three hours. The Designer read at 7:58:05 PM
  caused incident `roles-20261203040118`. The next read worked.
- At 9:39 PM the running kernel was `6.18.33.2-microsoft-standard-WSL2`. Both `/mnt/c` and
  `/mnt/d` were 9p mounts with `trans=fd,msize=65536`. The page size was 4096 bytes, WSL had
  been up 21 days and `MemAvailable` was 17,603,168 KiB. The two zones had 75 free order-7 blocks
  in all and one order-8 block. The rolling 24-hour kernel journal contained 63 order-4
  allocation reports, 51 with `p9_fcall_init` in the logged stack.
- From 9:41:00 to 9:42:00 PM, a read-only probe reopened `/mnt/c/Windows/win.ini` and the
  Dispatcher's `state.json` and `journal.jsonl` under `/mnt/d`. It read up to 65,536 bytes per
  file with Python buffering off and paused 250 ms between rounds. All 696 reads succeeded
  (232 per file), with zero new order-4 reports naming `p9_fcall_init` in the same minute. The
  intermittent failure was absent during that sample, so this minute cannot measure a reduction.

## Host trials

| Trial | Result |
| --- | --- |
| Smaller msize | UNMEASURED. Archmagi's sudo requires interactive authentication. |
| Timed manual compaction | UNMEASURED. Archmagi's sudo requires interactive authentication. `vm.compaction_proactiveness` was already 50 at baseline. |

The WSL source appends manual mount options after its default 9p msize. The Archmagi trial still
needs to check the effective option. The kernel's `compact_memory` control requests compaction of
all zones and can cause latency as pages move. [WSL DrvFs source](https://github.com/microsoft/WSL/blob/master/src/linux/init/drvfs.cpp),
[Linux VM controls](https://docs.kernel.org/admin-guide/sysctl/vm.html#compact-memory).

Use normal interactive sudo on Archmagi. Run the trials during a recurrence that can be measured.

1. On a fresh temporary mountpoint, use `sudo mount -t drvfs D: "$probe" -o ro,msize=16384`.
   Verify `msize=16384` with `findmnt -M "$probe"` before counting reads. Interleave the same
   requests against the current and trial mounts at the same cadence. Count ENOMEM and all
   attempts for each mount. Save kernel reports for the same interval and unmount the trial with
   `sudo umount "$probe"`. The normal drive mounts keep serving.
2. Time a one-shot `sudo sh -c 'echo 1 > /proc/sys/vm/compact_memory'` on the current mounts.
   Capture `/proc/buddyinfo` immediately before and after, then repeat the same workload and
   compare to an equal pre-trial interval. Track order-4 reports with `p9_fcall_init` as well as
   visible read errors. Check again for recurrence before considering recurring compaction.

Use an interval with observed baseline failures for an effectiveness claim. Record both time
windows, operation counts and allocation failure counts. If both sides see zero failures,
record that the comparison could not measure a reduction.
