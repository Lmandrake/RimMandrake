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
| Smaller msize | MEASURED. 0/720 raw ENOMEM at 65,536 bytes and 0/720 at 16,384 bytes. Zero shared order-4 reports with `p9_fcall_init`. Reduction inconclusive. |
| Timed manual compaction | MEASURED. 0/720 raw ENOMEM before, 0/720 after. Zero order-4 reports with `p9_fcall_init` in each window. Reduction inconclusive. |

At 6:25:44 AM PST on 2026-12-04, Archmagi had been up since 4:30:50 AM PST.
The readable kernel journal had zero order-4 allocation reports and zero
`p9_fcall_init` matches since boot. The D: mount still had `trans=fd,msize=65536`
and `vm.compaction_proactiveness` was 50. `sudo -n -l` listed the three approved
helper actions. This was a readiness check. Neither trial ran in this window.

At 6:39:20.784 AM PST on 2026-12-04, Archmagi logged an order-4 failure in
`p9_fcall_init` during a directory read. The interleaved trial ran from
6:44:33 to 6:45:33 AM PST. It alternated reads and directory listings on the
65,536-byte D: mount and the read-only 16,384-byte probe. The helper unmounted
the probe before the compaction comparison.

The compaction baseline window was 6:45:32.763508 to 6:46:32.763508 AM PST.
It includes all baseline attempts, which started at 6:45:33 AM PST and
finished before compaction. The helper call ran from 6:46:32.763508 to
6:46:32.789267 AM PST, about 26 ms. The after window was 6:46:33 to 6:47:33 AM
PST. Both phases used the normal D: mount with `msize=65536` and
`vm.compaction_proactiveness=50`. The before and after snapshots contained
7,526 and 7,553 free order-4 blocks across the two zones.

The recurrence preceded the read windows by about five minutes. The trial
readers returned no ENOMEM in any window and the kernel journal contained
no matching order-4 reports in those windows. These samples cannot tell
whether either intervention lowers the failure rate.

### 2026-12-04 readings

```json
{
  "host": "Archmagi",
  "msize": {
    "start": "2026-12-04T06:44:33-08:00",
    "end": "2026-12-04T06:45:33-08:00",
    "recurrence": {
      "timestamp": "2026-12-04T06:39:20.784301-08:00",
      "report": "python3: page allocation failure: order:4, mode:0x40c40(GFP_NOFS|__GFP_COMP), nodemask=(null),cpuset=/,mems_allowed=0\n ? p9_fcall_init+0x33/0x80\n p9_fcall_init+0x33/0x80\n ? p9_fcall_init+0x33/0x80"
    },
    "workload": "Each 250 ms round reopens dispatcher/state.json and dispatcher/journal.jsonl and reads at most 65536 bytes unbuffered from each. It also enumerates the same dispatcher directory once. No retry. D: base is /ClaudeWork/rimmandrake/dispatcher.",
    "control": {
      "attempts": 720,
      "enomem": 0,
      "findmnt": "/mnt/d D:\\ 9p rw,noatime,aname=drvfs;path=D:\\;uid=1000;gid=1000;symlinkroot=/mnt/,cache=0x5,access=client,msize=65536,trans=fd,rfd=6,wfd=6"
    },
    "probe": {
      "attempts": 720,
      "enomem": 0,
      "findmnt": "/mnt/rm9pprobe D: 9p ro,relatime,aname=drvfs;path=D:;symlinkroot=/mnt/,cache=0x5,access=client,msize=16384,trans=fd,rfd=3,wfd=3"
    },
    "order4_p9": 0,
    "kernel_reports": []
  },
  "compaction": {
    "workload": "Each 250 ms round reopens dispatcher/state.json and dispatcher/journal.jsonl and reads at most 65536 bytes unbuffered from each. It also enumerates the same dispatcher directory once. No retry. D: base is /ClaudeWork/rimmandrake/dispatcher.",
    "recurrence": {
      "timestamp": "2026-12-04T06:39:20.784301-08:00",
      "report": "python3: page allocation failure: order:4, mode:0x40c40(GFP_NOFS|__GFP_COMP), nodemask=(null),cpuset=/,mems_allowed=0\n ? p9_fcall_init+0x33/0x80\n p9_fcall_init+0x33/0x80\n ? p9_fcall_init+0x33/0x80"
    },
    "compaction": {
      "start": "2026-12-04T06:46:32.763508-08:00",
      "end": "2026-12-04T06:46:32.789267-08:00",
      "elapsed_seconds": 0.02575581000019156
    },
    "before": {
      "findmnt": "/mnt/d D:\\ 9p rw,noatime,aname=drvfs;path=D:\\;uid=1000;gid=1000;symlinkroot=/mnt/,cache=0x5,access=client,msize=65536,trans=fd,rfd=6,wfd=6",
      "compaction_proactiveness": 50,
      "start": "2026-12-04T06:45:32.763508-08:00",
      "end": "2026-12-04T06:46:32.763508-08:00",
      "attempts": 720,
      "enomem": 0,
      "order4_p9": 0,
      "kernel_reports": [],
      "buddyinfo": "Node 0, zone    DMA32   8416   7177   5294   3662   2103    696    143     19      2      2     16 \nNode 0, zone   Normal  30810  12020   2557   8748   5423   1813   1284    287     23      9      0 \n",
      "scheduled_start": "2026-12-04T06:45:33-08:00"
    },
    "after": {
      "buddyinfo": "Node 0, zone    DMA32   8958   6923   5197   3656   2130    695    146     18      2      2     16 \nNode 0, zone   Normal  30092  11906   2551   8709   5423   1813   1284    287     23      9      0 \n",
      "findmnt": "/mnt/d D:\\ 9p rw,noatime,aname=drvfs;path=D:\\;uid=1000;gid=1000;symlinkroot=/mnt/,cache=0x5,access=client,msize=65536,trans=fd,rfd=6,wfd=6",
      "compaction_proactiveness": 50,
      "start": "2026-12-04T06:46:33-08:00",
      "end": "2026-12-04T06:47:33-08:00",
      "attempts": 720,
      "enomem": 0,
      "order4_p9": 0,
      "kernel_reports": []
    }
  }
}
```

The WSL source appends manual mount options after its default 9p msize. The Archmagi trial still
needs to check the effective option. The kernel's `compact_memory` control requests compaction of
all zones and can cause latency as pages move. [WSL DrvFs source](https://github.com/microsoft/WSL/blob/master/src/linux/init/drvfs.cpp),
[Linux VM controls](https://docs.kernel.org/admin-guide/sysctl/vm.html#compact-memory).

Run the trials on Archmagi during a recurrence. Use `journalctl -k -b` to
confirm the order-4 allocation report and `p9_fcall_init` in the same stack.
Record its timestamp and report excerpt before starting the comparison.

1. Verify that `/mnt/rm9pprobe` is unmounted. Run `sudo -n /usr/local/sbin/rm-9p-trial mount`.
   Use `findmnt` to verify `msize=16384` and `ro` on that probe and record the live `/mnt/d`
   options. Alternate identical unbuffered read attempts against both D: mounts in one window.
   Use the same relative file names, read size and cadence. Count ENOMEM and all attempts per
   mount. Count the kernel reports once for the shared window. Unmount the probe on exit with
   `sudo -n /usr/local/sbin/rm-9p-trial umount`. The normal drive mounts keep serving.
2. On the normal D: mount, sample a baseline window during a recurrence. Capture
   `/proc/buddyinfo`, then time `sudo -n /usr/local/sbin/rm-9p-trial compact`. Capture
   `/proc/buddyinfo` again as soon as the command returns. Repeat the same workload for an
   equal interval. Record the effective msize and `vm.compaction_proactiveness` in both
   windows. Count the order-4 reports with `p9_fcall_init` and raw ENOMEM in each window.

Use an interval with observed baseline failures for an effectiveness claim. Record both time
windows, operation counts and allocation failure counts. If both sides see zero failures,
record that the comparison could not measure a reduction. See the [trial boundary](archmagi-boundary.md)
for the evidence format and runnable check.
