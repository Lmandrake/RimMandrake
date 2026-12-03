# What makes the Windows file bridge (dllhost.exe, Plan9FileSystem) burn a core on Archmagi

Item `RIMMANDRAKE_MEASURE_WINDOWS_FILE_BRIDGE_ONE_CORE_FIFTEEN_CPU_DAYS`. Measured 2026-12-03, 10:33 to 10:56 AM PST,
by a detached BENCH run on SteveDesktop that reached Archmagi over Tailscale SSH. Measure only: nothing was built or
changed on either machine except the bpftrace package on SteveDesktop.

## The answer

The three largest callers on Archmagi, over a 10-minute window (10:38 to 10:48 AM PST), with the share of the time that
Linux tasks spent waiting on the file server, and the dllhost.exe CPU that share stands for:

| caller | its files on the Windows disk | share of 9P wait | dllhost.exe CPU it stands for | what moving its files to the Linux disk would save |
|---|---|---|---|---|
| The RimMandrake mirror refresh (`rm-mirror.timer`, `src/RimMandrake/Utils/mirror.py sync --timer`): one `git checkout -q -f --detach origin/main` with work tree `/mnt/d/Luke/dev/RimMandrake` | the 67,247 tracked files of `D:\Luke\dev\RimMandrake`, each `lstat`ed by every refresh | 28.9 % in the window; about 20 % over an hour (one run of about 55 s every 16 min) | 0.23 cores in the window; about 0.16 cores over an hour | about 0.16 cores. But this work tree exists to be a Windows path, so a move defeats it; the saving is reachable only by a refresh that touches fewer files |
| Lodestar's sweep (`~/dev/Lodestar/bin/sync.py --quiet`) and its `git` children | the 24 repos of `~/dev`, which on Archmagi is a link to `/mnt/d/Luke/dev`; the 883 trees of `D:\ClaudeWork\retired-trees`; the whole `D:\ClaudeWork\backups` tree, walked by `retired_trees._bundle_for` once for each retired tree | 24.5 % | 0.19 cores | about 0.19 cores, all the time: the sweep runs back to back (see below) |
| The RimMandrake pipeline ticks and tools (254 processes: `maturation_dispatch.py`, `maturation_now.py`, `testq.py`, `coverage.py`, `findings_fold.py`, `ingest.py`, `ops_watch.py`, `account_plan.py`, `work_router.py`, `detached_helper.py`, `run_alive.py`, ...) | their state under `D:\ClaudeWork\rimmandrake` (`dispatcher\`, `dispatcher\maturation\`, `dispatcher\detached\`, `testq\`, `testq\done\`, `switching_plan\`, `router\`, `ops_watch\`), because the agent storage root on Archmagi is `D:\ClaudeWork` | 26.2 % | 0.21 cores | about 0.2 cores, if their state moved to the Linux disk and no Windows program needs to read it there (not checked) |

The remaining waits: tree-check selftests of RimMandrake 10.0 % (0.08 cores; `selftest_ask_lane.py` alone 6.9 %, files
not named: it holds no file open under /mnt when sampled), Claude Code CLIs 8.9 % (0.07 cores; sessions whose working
directory is under `/mnt/d/Luke/dev`, and the detached-run logs in `D:\ClaudeWork\rimmandrake\dispatcher\detached\`),
and everything else 1.4 %.

All three named callers together stand for about 0.6 of the 0.79 cores that dllhost.exe used in the window.

## The list with counts (Archmagi, 10:38 to 10:48 AM PST)

The sampler swept every task 57,371 times in 600 s and found a task waiting on the file server 141,315 times: a mean
of 2.46 tasks waiting at any moment. These are samples of waiting, not counts of calls: no call counter runs on
Archmagi without root (see "How it was measured"). Groups: A mirror refresh, B Lodestar sweep, C RimMandrake pipeline
ticks and tools, D Claude Code CLIs, E RimMandrake tree-check selftests, F other. The 20 largest programs:

| program | processes | samples in a 9P wait | share | group |
|---|---|---|---|---|
| `git --git-dir=/home/mandrake/rm/mirror.git` | 1 | 40866 | 28.9 % | A |
| `dev/Lodestar/bin/sync.py` | 1 | 28831 | 20.4 % | B |
| `claude` | 9 | 11332 | 8.0 % | D |
| `src/RimMandrake/Utils/testq/selftest_ask_lane.py` | 2 | 9796 | 6.9 % | E |
| `src/RimMandrake/rimflow/maturation_dispatch.py` | 10 | 7212 | 5.1 % | C |
| `src/RimMandrake/Utils/maturation_now.py` | 10 | 3747 | 2.7 % | C |
| `src/RimMandrake/Utils/testq/testq.py` | 42 | 3717 | 2.6 % | C |
| `git pack-objects` | 1 | 2812 | 2.0 % | B |
| `facing_scale_lint.py` | 1 | 2409 | 1.7 % | C |
| `src/RimMandrake/Utils/testq/coverage.py` | 6 | 1965 | 1.4 % | C |
| `git -C` | 21 | 1927 | 1.4 % | B |
| `src/RimMandrake/Utils/telemetry/pull_games.py` | 10 | 1558 | 1.1 % | C |
| `src/RimMandrake/Utils/findings_fold.py` | 5 | 1378 | 1.0 % | C |
| `src/RimMandrake/Utils/testq/ingest.py` | 5 | 1364 | 1.0 % | C |
| `2.1.331` | 1 | 1304 | 0.9 % | D |
| `src/RimMandrake/Utils/codebase_now.py` | 1 | 1187 | 0.8 % | C |
| `src/RimMandrake/Utils/ops_watch.py` | 11 | 1169 | 0.8 % | C |
| `src/RimMandrake/Utils/account_plan.py` | 2 | 1159 | 0.8 % | C |
| `src/RimMandrake/rimflow/selftest_dispatch_pilot_holder.py` | 1 | 1078 | 0.8 % | E |
| `src/RimMandrake/Utils/ops_core/testing_metrics.py` | 1 | 1072 | 0.8 % | C |

## What dllhost.exe is [measured]

- On Archmagi, process 23580 runs `C:\Windows\system32\DllHost.exe /Processid:{DFB65C4C-B34F-435D-AFE9-A86218684AA8}`.
  The one CLSID registered under that AppID is `{AFC7B6DE-D642-41B7-AB0C-A01019510741}`, named `Plan9FileSystem`.
  It is the 9P file server that carries the Linux side's file calls on `/mnt/c`, `/mnt/d` and `/mnt/e`.
- Direction: a Linux loop of 20,000 `os.stat` calls on one file under `/mnt/d` raised the same server's CPU on
  SteveDesktop by about 7.4 CPU-seconds in 15 s (about 0.48 cores, for one Linux thread). So Linux reads of Windows
  files cost this process. (The other direction, Windows reading `\\wsl$`, is served inside the Linux VM.)
- Its CPU since its start, 2026-11-11 00:05 AM: 1,378,087 CPU-seconds at 10:48 AM PST on 2026-12-03, which is 15.95
  CPU-days, a mean of 0.71 cores over 22.4 days. Archmagi has 14 logical processors.
- In the 60 s window from 10:37 AM: 56.3 CPU-seconds in 60.7 s, 0.93 cores. In the 10-minute window from 10:38 AM:
  472.5 CPU-seconds in 601.0 s, 0.79 cores.
- SteveDesktop runs the same server (process 15528, same AppID). It used 13.3 CPU-seconds in 304 s (0.04 cores) for
  135,373 9P requests: about 100 microseconds of server CPU per request. There `~/dev` is on the Linux disk.

## Why the Lodestar sweep is a constant load [measured]

- `~/dev/.lodestar/sync-progress.json` at 10:48 AM: the sweep started at 10:08 AM, ran 2,580 s, and was at repo 6 of 24.
  The run before it held the sweep lock for 244 minutes (its `skipped` line). So one sweep follows the next, and the
  sweep's share of the server is about the same at every hour.
- `retired_trees.inspect` (Lodestar `bin/retired_trees.py`) calls `_bundle_for` for every retired tree, and
  `_bundle_for` runs `os.walk` over the whole `D:\ClaudeWork\backups` tree each time. With 883 retired trees, a sweep
  walks that tree 883 times. Each tree also costs `git rev-parse` twice, `git remote get-url`, `git fetch origin --prune`
  and `git merge-base`, all on `/mnt/d`. The sampled open files of `sync.py` were directories under
  `D:\ClaudeWork\backups\leftovers\...` (10:38 AM, 3 of 300 samples). At 10:50 AM, on repo Hestia, it waited on 9P
  in 206 of 600 samples with no file open (path lookups that the sampler cannot name).

## How it was measured

The item asked for `strace -c` or bpf counts on Archmagi. Neither runs there without root: `strace`, `bpftrace` and
`perf` are not installed, `sudo` asks a password, and `kernel.yama.ptrace_scope` is 1. (`wsl.exe -u root` would route
around the sudo password, which is a stop; it was not used.) So two instruments were used:

1. `p9_count.bt` (bpftrace, root, SteveDesktop only): counts every `p9_client_rpc` call by process and 9P message
   type, and the time each process waits for the answers. 9P requests in 300 s: getattr 39,333, walk 34,066,
   clunk 31,555, read 21,168, write 3,702, lopen 2,194, others under 2,000 (`data/stevedesktop_bpf_300s_20261203_summary.txt`).
2. `p9_sampler.py` (no root): every 10 ms, reads `/proc/<pid>/task/<tid>/wchan` of every task of the user. A task
   whose wchan starts with `p9_` is waiting on the file server. Samples per process are proportional to the time that
   process keeps the server busy. It records each such process's command line, working directory and open files under
   `/mnt`. Tasks of other users (root) read as unreadable, never as zero: 15 % of the task reads on Archmagi.

Calibration, SteveDesktop, 300 s, both instruments at once (`data/stevedesktop_sampler_300s_20261203.json`):

- The sampler's share and bpftrace's share of 9P wait time differ by a total variation distance of 0.17. Nine of the
  ten processes that bpftrace ranks highest are also in the sampler's top ten. The largest share error was 7 points
  (augurd: 22.6 % sampled, 15.8 % by bpftrace).
- The sampler follows wait time, not request count. One process with 2.6 % of the requests had 15.8 % of the wait.
- Server CPU per second of Linux wait: 0.37 over all of SteveDesktop's traffic, 0.48 for a `stat` loop, 0.32 for a
  directory walk. On Archmagi: 0.79 cores for a mean of 2.46 tasks waiting, so 0.32. So a share of wait time is a
  fair stand-in for a share of the server's CPU, to within about a third. The "cores" columns above rest on that.

Reproduce (Archmagi, as the user; scripts in this folder):

```
python3 p9_sampler.py --seconds 600 --interval 0.01 --out /tmp/s.json
python3 p9_aggregate.py /tmp/s.json 30 --dll-cores <dllhost cores in the same window>
```

dllhost.exe CPU: `Get-Process -Id <pid>` `.CPU` before and after the window (PowerShell).

## What this does not cover

- One 10-minute window and one 60-second window on one morning. The pipeline's load changes with the work. The 60 s
  window (10:37 AM) had a one-off agent run of `facing_scale_lint.py gate --repo` at 17.6 % (it globs the RimWorld Data
  and Mods folders on `/mnt/c`) and no mirror refresh.
- Root-owned processes on Archmagi (15 % of task reads) are not sampled.
- Short 9P calls are under-counted by the sampler compared with long ones (calibration above).
- The files behind path lookups with no open file are not named on Archmagi. The `selftest_ask_lane.py` files are
  not named.
- Raw sampler data: `data/archmagi_sampler_600s_20261203.json`, `data/archmagi_sampler_60s_20261203.json`.
