# Readings: the commands and the raw values behind the disk layout study (2026-12-12)

The study is `study.md` beside this page. Every reading here was taken on Sat 2026-12-12 between 1:16 PM and 2:10 PM
PST by one detached worker on SteveDesktop, unless a line gives another date. Windows values come from PowerShell,
which prints 1 GB as 1,073,741,824 bytes. The worker changed no setting. It wrote four read-only scripts to
`C:\SteveDesktop\diag\` (`ds_census.ps1`, `ds_census2.ps1`, `ds_census3.ps1`, `ds_winio.ps1`) and made and removed
test trees of 821 MB in `/tmp/ds-study`, `/home/mandrake/rmbig/scratch/ds-study` and `/home/mandrake/rm/scratch/ds-study`.

## The load while the readings were taken

`/proc/pressure/io` full avg60 and `/proc/loadavg` on SteveDesktop: 38.86 and 28.11 at 1:16 PM; 42.0% over a 30 s
window at 1:20 PM; 18 to 34 during the tree benchmark; 4.28 at 2:01 PM. The jam of the morning was ending. The
worker's own two size walks (`du`, 169 s and 1,107 s) added load between 1:40 PM and 2:00 PM.

## SteveDesktop: the machine

| reading | command | value |
|---|---|---|
| disks | `Get-PhysicalDisk` | WDC WD141KFGX-68FH9N0, HDD, SATA, 13,039 GB, Healthy; KINGSTON SNV3S1000G, SSD, NVMe, 932 GB, Healthy |
| volumes | `Get-Volume` | `D:` 13,039 GB, 9,552.9 free; `C:` 930.9 GB, 25.0 free |
| SMART counters | `Get-StorageReliabilityCounter` | this counter needs an administrator right, which the ssh session does not have; `HealthStatus` Healthy above is the reading taken |
| board, processor, memory | `Win32_BaseBoard`, `Win32_Processor`, `Win32_ComputerSystem` | ASUS ROG STRIX Z490-G GAMING (WI-FI); Intel i9-10900K, 18 logical processors; 128 GB |
| page file | `Win32_PageFileUsage` | `C:\pagefile.sys`, 8,192 MB, 749 MB in use |
| WSL | `wsl.exe --version`, `wsl.exe --help` | 3.0.5.0, kernel 6.18.58.1; `--manage` has `--move`, `--resize`, `--compact`, `--set-sparse`; no `.wslconfig` file (WSL memory is the default, 62 GB) |
| WSL disk files | `ls -l` | `D:\WSL\Ubuntu\ext4.vhdx` 302,547,730,432 bytes; `C:\WSL\rmssd\rm.vhdx` 85,903,540,224 bytes |
| mounts | `df -hT`, `mount` | `/` is `/dev/sdd`, ext4, 1,007 GB, 277 GB used, options `rw,relatime,discard,data=ordered`; `/home/mandrake/rm` is `/dev/sde`, ext4, 79 GB, 63 GB used, `rw,noatime`; `/tmp` and `/dev/shm` are tmpfs, 32 GB each |
| block settings | `/sys/block/sd[de]/queue/*` | scheduler `none` (also offered: `mq-deadline`, `kyber`), `nr_requests` 1584, both disks report `rotational` 1 |
| writeback | `sysctl vm.dirty_*` | `dirty_ratio` 20, `dirty_background_ratio` 10, `dirty_expire_centisecs` 3000 |
| memory | `free -g`, `/proc/meminfo` | 62 GB total, 11 used, 51 cache, swap 16 GB with 0 used; `Dirty` 78 MB |
| root tools | `sudo -n true`, `which fio` | no password-free `sudo`; `fio`, `ioping`, `iostat` are not installed |
| cgroup | `/sys/fs/cgroup/cgroup.controllers` | `io` exists at the root; a user unit has no `io.stat` (the controller is not handed down) |

## SteveDesktop: the disks under load

A 30 s window of `/proc/diskstats`, 1:20 PM (PSI io full 42.0%, load 18):

```
dev        r/s   rMB/s  r_await      w/s   wMB/s  w_await   util%    aqu  disc/s discMB/s  fl/s fl_await
sdd      341.8    1.94     26.7     41.2    2.28    166.0   100.0   16.1     6.9     9.06   0.7    233.5
sde       47.3    1.11      1.1      5.4    0.37      8.3     0.7    0.1     0.0     0.00   0.2      0.8
```

A 30 s window of the Windows counters `\PhysicalDisk(*)\...`, 1:29 PM (PSI io full 4 to 15%):

```
D:  667 reads/s  2.7 MB/s read   20 writes/s  3.5 MB/s write  queue 1.8    9.2% idle
C:  1.4 reads/s                   9 writes/s  0.1 MB/s write  queue 0.003  99.7% idle
```

The processes that read and wrote most in a 20 s window (`/proc/<pid>/io`): one `publish.py` of a Codex scan-fix clone
wrote 6.6 MB/s; a `find /home/mandrake /opt /mnt/c -name dotnet -o -name Assembly-CSharp.dll -o -name 0Harmony.dll`
of an agent read the whole time.

## One publish's selection tree on three media

The command is the body of `publish.py selection_tree`, with a flush, a walk and a remove added:
`git clone -q --shared --no-checkout <clone> <room>`; `git -C <room> sparse-checkout set --no-cone '*.py' '*.json'`;
`git -C <room> checkout -q --detach HEAD`; `sync -f <room>`; `find <room> -type f | wc -l`; `rm -rf <room>`;
`sync -f <parent>`. 18,700 files each time. The value in brackets is PSI io full avg10 at the start.

| medium | write | flush | walk | remove | flush | total |
|---|---|---|---|---|---|---|
| RAM `/tmp` [19.4] | 3.4 s | 0.0 | 0.0 | 0.2 | 0.0 | 3.7 s |
| hard disk `/home/mandrake/rmbig/scratch` [16.3] | 4.2 s | 25.3 | 0.0 | 0.4 | 1.9 | 31.9 s |
| NVMe `/home/mandrake/rm/scratch` [39.7] | 3.5 s | 0.4 | 0.0 | 0.4 | 0.0 | 4.4 s |
| RAM [35.9] | 3.5 s | 0.0 | 0.0 | 0.2 | 0.0 | 3.7 s |
| hard disk [27.7] | 4.2 s | 15.8 | 0.1 | 0.4 | 1.7 | 22.1 s |
| NVMe [46.2] | 3.9 s | 0.4 | 0.1 | 0.4 | 0.0 | 4.9 s |
| RAM [29.2] | 3.7 s | 0.0 | 0.0 | 0.2 | 0.0 | 3.9 s |

The write step is the same on each medium because it fills memory. The flush is the disk: 821 MB in 15.8 to 25.3 s
is 32 to 52 MB/s on the hard disk under that load.

## The tree, counted

`git ls-tree -r -l HEAD` at `ea4939a59b`, grouped: whole tree 75,940 files, 6,116 MB; media (the slim clone's list of
suffixes) 23,452 files, 4,278 MB; slim 52,488 files, 1,838 MB; `*.py` and `*.json` 18,672 files, 821 MB; the style
tree's fixed folders 6,547 files, 90 MB. Largest folders: `design` 1,574 MB, `Transient` 761 MB,
`src/RimMandrake/FlowWorks` 755 MB, `src/RimStarWars/SWBestiary` 377 MB, `world` 336 MB, `infrastructure` 280 MB.

## The publish door log

`D:\ClaudeWork\logs\rimmandrake\publish_door.jsonl` on SteveDesktop: 3,661 rows with `start` and `total_s`, from
2026-12-02 11:01 PM to 2026-12-12 1:20 PM. For each row, the count of earlier rows whose `start + total_s` is later
than this row's `start` is "publishes already running". Period A is from 2026-12-03 8:00 PM to 2026-12-11 12:48 PM;
period B is after that. Medians and 90th percentiles of `total_s`:

| already running | A median | A p90 | A n | B median | B p90 | B n |
|---|---|---|---|---|---|---|
| 0 | 37.6 | 145.5 | 1,226 | 57.1 | 177.0 | 271 |
| 1 to 2 | 62.3 | 178.0 | 828 | 78.5 | 222.9 | 357 |
| 3 to 5 | 90.4 | 616.8 | 302 | 179.4 | 505.2 | 67 |
| 6 to 9 | 96.2 | 1,713.2 | 57 | 396.2 | 2,258.0 | 27 |
| 10 or more | none | none | 0 | 974.3 | 2,267.3 | 128 |

Today by hour (publishes started, median `total_s`, most running at a start): 00: 43, 84.2, 3. 01: 20, 86.4, 2.
02: 23, 100.6, 2. 03: 54, 73.9, 3. 04: 50, 80.1, 3. 05: 43, 57.2, 3. 06: 11, 32.1, 0. 07: 6, 55.8, 1. 08: 6, 59.2, 0.
09: 25, 71.0, 2. 10: 62, 548.4, 25. 11: 50, 853.2, 27. 12: 49, 960.2, 20. 13: 20, 190.1, 11.

`python3 src/RimMandrake/Utils/run_speed.py report` (727 rows): kind `helper`, `clone_s` on the large volume n=48,
median 26.8 s, worst 171.4 s; `publish_s` per run, large n=51 median 642.8 s, fast n=266 median 485.5 s.

## What fills each place

`C:` by `robocopy <dir> NULL /L /S /BYTES /XJ` (a listing; it reads no file):

- `C:\Users` 685.2 GB, 404,981 files. `C:\Users\sjlewis\OneDrive` 565.5 GB, 169,543 files, of which
  `C:\Users\sjlewis\OneDrive\Desktop\old_computer` 561.8 GB, 168,754 files, folder last written 2020-08-29. Of the
  168,773 files under `OneDrive\Desktop`, 1 is cloud-only, 3 were written in the last 90 days.
- `C:\Users\sjlewis\AppData` 108.9 GB: `LocalLow\Ludeon Studios` 28.5 (the live game's data), `LocalLow\Ludeon Studios
  old` 25.1 (Steve's), `Local\Packages` 14.1, `Local\Google` 13.0, `Local\Temp` 6.4.
- `C:\WSL` 80.0; `C:\Program Files (x86)` 39.2 (Steam 14.5); `C:\Windows` 33.9; `C:\ProgramData` 20.9 (Backblaze 7.0);
  `C:\Program Files` 18.7; `C:\Users\sjlewis\Downloads` 9.2; `C:\pagefile.sys` 8.

The WSL root volume by `du -x -d1` (169 s for `/home/mandrake`, 1,107 s for `/`): `/home/mandrake` 239 GB:
`rmbig` 184, `rm-trees` 23, `mutation` 11, `rimmandrake-dirty-review` 6, `.local` 4, `.claude` 4, `.seat-tmp` 3,
`.codex` 3. `/var` 6, `/usr` 3. A second walk of `rmbig` 20 minutes later (112 s): `scratch/BENCH` 143.3 GB in 17
Codex job clones of 8.2 to 8.7 GB each; `runs/clones` 51.0 GB. Inside one Codex job clone of 8.7 GB:
`.git/rm-treecheck-text` 6,055 MB, `.git/objects` 751 MB, the slim tree 1.9 GB.
`ls -d /home/mandrake/rmbig/*/*/*/.git/rm-treecheck-*/`: 17 under `scratch/BENCH`, 5 under `runs/clones`, of 23
clones; the same pattern under `/home/mandrake/rm` finds 0. `stat` of the 17: first made 10:10 AM, last 12:20 PM.

The publish of this page's first version (`d7018855c7`, started 2:11 PM with PSI io full avg10 at 70.5, two text
files) printed: "tree checks: the commit is what lands, running them on a full checkout ... the kept tree
rm-treecheck-text, made fresh (none kept yet) (156.8 s, wrote 6302 MB)". The publish took 374 s from start to its
last line. After it, this run's clone held `.git/rm-treecheck-text` and its `.git` was 6.1 GB (55 MB before).

`~/.local/state/rm-ssd/pool_room.json` at 1:13 PM: verdict SHORT; `/home/mandrake/rm` 16.18 GB free of 83.96; floor
12.0; 3 clones; largest 6.55 GB; kept trees `rm-treecheck-kept-0` 6.15 GB and `rm-treecheck-kept-1` 5.76 GB under
`/home/mandrake/rm-trees/treecheck-kept`.

## The Conductor's readings of this morning, checked

| the Conductor's reading | this run's reading |
|---|---|
| the WSL root is `D:\WSL\Ubuntu\ext4.vhdx` on the WD hard disk; `C:` has 25 GB free | the same |
| the WSL root used 211 GB | 277 GB two hours later; the growth is the private check trees |
| `/proc/pressure/io` full 46 to 89; the disk is the limit, not the processors | 38.9 falling to 4.3 as the Codex jobs ended; `sdd` 100% busy at 4 MB/s |
| `~/rm/runs/clones` is on another filesystem than `/` | it is `/dev/sde`, the 80 GiB fixed disk `C:\WSL\rmssd\rm.vhdx`, since 2026-11-25 |
| not memory paging | the same: swap 0 used, 51 GB cache |
| `D:` queue 81.5, `D:` wrote 90 MB/s | at 1:29 PM, with the jam ending: queue 1.8, 3.5 MB/s written, 667 reads a second |
| Backblaze reads `D:\ClaudeWork` | `bzinfo.xml` now excludes `d:\claudework\` and `d:\wsl\` (a copy `bzinfo.xml.before_rimmandrake_exclude_20261212` lies beside it); the schedule reads `continuously`; its transfer rate was not readable without an administrator right |
| the jam was a publish storm | yes: up to 27 publishes at once from 10 AM to 1 PM, and each hard-disk clone wrote a private 6 GB tree |

## Archmagi (over `ssh mandrake@archmagi-wsl`, 1:32 PM)

- Disks: three KINGSTON SFYRD4000G (NVMe, 3,726 GB each: `C:` 2,122 GB free, `D:` 1,243 free, `E:` 2,751 free) and
  one WDC WD142KFGX hard disk (`F:`, 13,039 GB, 12,698 free). All Healthy. 63 GB of memory.
- WSL: `E:\WSL\Ubuntu\ext4.vhdx`; `/` is `/dev/sdd`, 1,007 GB, 711 used; no second Linux disk; `.wslconfig` has
  `memory=28GB`, `swap=16GB`, `autoMemoryReclaim=gradual`, `sparseVhd=true`; swap 3 GB in use.
- `/proc/pressure/io` full avg60 7.06, avg300 5.52; load 17.4 on 14 processors.

## Sources outside the repo

- The board's two M.2 sockets and six SATA ports: ASUS, ROG STRIX Z490-G GAMING (WI-FI) specification page,
  `https://rog.asus.com/sg/motherboards/rog-strix/rog-strix-z490-g-gaming-wi-fi-model/spec`.
- Sparse WSL disks were switched off for possible data corruption and are marked experimental:
  `https://github.com/microsoft/WSL/issues/13075` and `https://learn.microsoft.com/en-us/windows/wsl/disk-space`.

## History sources inside the repo

- The ledger events of `STEVE_POST_DIAGNOSE_FIVE_MINUTE_BOOT` (the `old_computer` check of 2026-11-01),
  `RIMMANDRAKE_MOVE_STEVEDESKTOP_CLONES_TO_SSD_LINUX_DRIVE_SITS_ON_HARD_DISK`,
  `RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS`,
  `RIMMANDRAKE_RETURN_STEVEDESKTOP_POOL_TO_NVME_HE_MOVED_IT_THERE`,
  `RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT`, `RIMMANDRAKE_STEVEDESKTOP_TWO_DISKS_MEASURE_THEN_PLACE`.
- `python3 src/RimMandrake/rimflow/owner_rulings.py --grep <word>` for his words and their dates.
- `infrastructure/state/lessons/20261112T052305Z-BENCH-steve-wsl-vhdx-moved-hdd.md` (the move of 2026-11-11),
  `infrastructure/state/facts/steve_c_drive_fill_2026-11-03.md`, `infrastructure/stevedesktop/RUNBOOK.md` section
  "~/rm lives on its own disk on the NVMe", `design/specs/2026-12-02-stevedesktop-work-disk-room/plan.md`,
  `design/specs/2026-12-11-stevedesktop-two-disks/measurements.md`, `conversations/2026-11-12-0052-98ef7b42.md` (the
  card "Keep it on the hard disk").
