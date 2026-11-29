# What moves to the Linux drive: the fixes measured after, and the folders that ticks read (2026-11-28)

Item: `RIMMANDRAKE_DECIDE_WHAT_MOVES_INTO_WSL_CARD_PICKED_TIMING`. The owner asked on 2026-11-27: "Did we decide what to
copy over from windows to wsl and did we already do it? If so did it help?" The study before this page is
`one_page.md` and `load_users.md` (same folder). All figures are from Archmagi and are `[measured]` unless a line says
otherwise. The scripts are beside this file (`read_census.py`), and the raw readings are on Archmagi in
`D:\ClaudeWork\scratch\read_census_20261128\` (scratch, about 14 days).

## The answer in five lines

- **Nothing was copied.** His card of 6:18 PM PST 2026-11-26 picked "Time everything, fix by cause" over "Mirror the
  mods into WSL". Two stores were already on the Linux drive and stay there: the deploy index
  (`~/.local/state/rimmandrake/deploy_index/`, made by that card's fix) and the control database
  (`~/.local/state/rimmandrake/control/control.db`).
- **The fixes helped where they were aimed.** The ticket lane tick went from 325 s to 99 s (median), its outcome checks
  from 249 s to 40 s, a publish's wait for a check slot from 644 s to 44 s, and a deploy plan from 147 to 191 s to 9 to
  12 s. Most "after" readings ran at a lower machine load (6 to 9, against 22 to 52), so part of each gain is the load.
- **The pipeline tick got slower, not faster:** 37 s before, 92 s after (median wall; CPU 20 s to 46 s). The cause is new
  work, not the drive. This run fixed two drive-side parts of it (below). After them, the newest 20 ticks read a median
  wall of 52 s (`tick_peak_accept.py`, 6:50 PM PST 2026-11-28, load about 6).
- **Programs read the Windows drive hard on every tick.** In one hour, Python programs opened about 800,000 files on the
  Windows drives and made about 660,000 mkdir, rename and remove calls there. One open on `D:` costs 1.4 to 5.5 ms, and
  on the Linux drive 0.012 ms. Most of these reads are of machine state that no Windows program reads.
- **Decided (a delegated call, below): nothing moves now.** After the three fixes of this run, the drive costs the
  pipeline tick about 4 to 8 s of its 52 s and the test lane tick about 9 to 35 s of its 359 s; the larger causes are
  CPU work and readers that read the same files on every run (no item filed: a few seconds a run each). If a move is
  made later, the machine-only folders (`dispatcher`, `testq`, `metronome`, `ops_watch` and the small ones marked
  below) go, and `instances`, `conductor`, `build`, `scratch` and the folders of his look stay on `D:`.

## Did the fixes help: before and after

Sources: the systemd journal's `Consumed ... CPU time over ... wall clock time` line of each run (Archmagi), parsed by
the same rule as `evidence_wall.py`; the publish lines in the session transcripts of both machines, as in `evidence.md`
§2; two deploy plans run by this item. Three windows: the study week (2026-11-19 7:40 PM to 2026-11-26 7:40 PM), the day
before the fixes (2026-11-26 12:00 to 2026-11-27 12:00), and after every fix of `one_page.md` landed (2026-11-28 00:00
to 16:45). The fixes landed between 2026-11-26 7:35 PM and 2026-11-27 7:30 PM.

| action | study week (median / p90) | day before the fixes | after the fixes | CPU per run, day before → after (median) |
|---|---|---|---|---|
| ticket lane tick (`rm-list-dispatch`) | 169 s / 435 s | 325 s / 564 s | **99 s / 257 s** | 168 s → 60 s |
| ticket outcome checks (`rm-list-effect`) | 125 s / 348 s | 249 s / 509 s | **40 s / 98 s** | 168 s → 73 s |
| pipeline tick (`rm-maturation-dispatch`) | 47 s / 119 s | 38 s / 72 s | **101 s / 172 s** (92 s / 157 s from 10 AM) | 20 s → 51 s |
| status page (`rm-maturation-page`) | 32 s / 57 s | 42 s / 78 s | **30 s / 57 s** | 30 s → 22 s |
| stream collect (`rm-streams-collect`) | 47 s / 120 s | 98 s / 185 s | **68 s / 166 s** | 39 s → 27 s |
| metronome beat (`rm-metronome`) | 8.8 s / 24.8 s | 5.5 s / 22.0 s | **4.8 s / 17.5 s** | 2.0 s → 2.2 s |
| scratch reap (`rm-scratch-reap`) | 532 s / 3,679 s | 1,313 s / 2,954 s | **851 s / 4,150 s** | 457 s → 418 s |
| publish: wait for a tree-check slot | 441 s median, 94 waits a week | 644 s / 2,816 s, 62 waits | **44 s / 811 s, 8 waits** (SteveDesktop: 156 s, 4 waits) | |
| publish: pipeline checks | 283 s / 584 s | 433 s / 752 s, 102 runs | **671 s / 982 s, 35 runs** (SteveDesktop: 87 s / 803 s, 41 runs) | |
| deploy plan, Gimme Some Slack on ArchSmall | 147 s, 181 s, 191 s (load 24 to 42) | 56 s to 106 s after the index and listing fixes, 2026-11-26 and 27 (load 36 to 52) | **9.4 s, 11.6 s** (load 3.6, 2026-11-28 6:40 PM) | |

How to read it:

- Load: the study week read a load average of 22 to 52 on 14 cores. The readings taken on 2026-11-28 read 3.6 to 14
  (spot readings with `/proc/loadavg`; no record keeps the load of the whole window). CPU seconds per run depend on
  load less than wall seconds, so the CPU column is the fairer before/after.
- The publish line: fewer publishes ran on 2026-11-28 (93 helper launches on both machines by 4:45 PM, against 216 in
  the whole of 2026-11-27, counted from the brief files). So the shorter wait is partly the shorter line `[guess ~60%]`. The Archmagi pipeline
  checks took longer per run (433 s to 671 s); their cause is not measured here.
- The pipeline tick: the tick's fix (`cdec189bc4`) cut repeated work, but new work arrived with it. One dry tick, timed
  by function without a profiler (cProfile doubled some parts): Stage 6's in-game relation 29 s to 39 s, of which the
  installed-mod scan was 13 s to 29 s and the change relation 14 s; the status page's gather inside the tick 12 s to
  21 s. A blob-keyed parse cache would not help: 2,100 parses of 475 distinct texts cost 4.0 s.
- The test lane tick (`testq-tick`, not on the study's page) read 459 s median the day before and 359 s after, 384 s and
  324 s of CPU: about 0.8 of a core all the time.

## Fixed in this run, because the census found them

| commit | what | before → after |
|---|---|---|
| `ef1b3319b9` | `modset_builder`: a kept scan reads each install folder once, so the scans of ArchBig's and ArchSmall's installs share the DLC and 1,268 workshop folders (`design/specs/2026-11-28-scan-shares-folders/boundary.md`) | About.xml reads per dry tick 2,890 → 1,616; `_scan` 17 s to 29 s → 10 s to 14 s |
| `69e2e2cdcb` | `detached_helper.runs_dir`: made its folder on every call, so each read of a run record was a mkdir round trip to `D:` (`design/specs/2026-11-28-record-reads-make-no-folder/boundary.md`) | mkdir calls per dry tick about 3,990 → 8 |
| `350b3b3a3d` | `selftest_list_dispatch.py` and `selftest_codex_lane.py` ran the lane's dead-run chore over the live run records (`rm-codebase-now` runs both); each now has a temp state folder | live opens per run 56,206 and 58,141 → 0; `selftest_codex_lane.py` 89 s → 0.15 s |

## Folders under D:\ClaudeWork\rimmandrake that a tick reads, per hour

The census: a Python audit hook (`read_census.py`, installed as a `.pth` in the user's site folder) counted, in each
Python process that started between 4:48:29 and 5:48:29 PM PST on 2026-11-28, every file open, folder listing and
mkdir/rename/remove call on `/mnt/c`, `/mnt/d` and `/mnt/e`, and wrote one record per process at exit: 3,101 records.
The hour was ordinary: the pipeline timers, the test lane, two FlowWorks certificate reruns and a few helper runs.
The figures are from before the three fixes above.

What it does not see: programs that are not Python (git, `find`, a bash loop, PowerShell, the games); `os.stat` and
`os.path.exists` (Python raises no audit event for them; the installed-mod scan makes one stat for each About.xml);
Python started with `-I` or `-s`; processes started before 4:48:29 PM; processes that ended by a signal.

| folder | opens to read | opens to write | listings | mkdir, rename, remove | main users (events per hour) | a Windows program or the owner reads it | if a move is made |
|---|---:|---:|---:|---:|---|---|---|
| `dispatcher` | 454,208 | 1,412 | 2,055 | 654,768 | `rm-codebase-now` 456,676 (two selftests, fixed by `350b3b3a3d`); pipeline tick 276,949; status page 114,201; account-plan 68,644; ticket lane 54,379; `rm-run-alive` 46,711 | the helper briefs and finish logs, when he opens one | **move** |
|   of it `dispatcher\detached` | 367,428 | 65 | 339 | 56 | the two selftests 228,214; account-plan 33,896; ticket lane 24,811; run-alive 23,241; quiet-scan 11,601; helper launch 12,231 | as above | **move** |
|   of it `dispatcher\work_bundle` | 74,340 | 24 | 193 | 234 | pipeline tick 37,358 and status page 31,915: 778 bundle files each run | no | **move** |
|   of it `dispatcher` itself | 348 | 268 | 160 | 653,777 | the mkdir of each record read (fixed by `69e2e2cdcb`) | no | **move** |
| `testq` | 125,735 | 622 | 783 | 3,124 | `testq-tick` 81,557 (1,610 `done` files read each run); stream collect 37,199; outcome checks 6,468 | no | **move** |
|   of it `testq\done` | 116,361 | 2 | 114 | 2 | as above | no | **move** |
| `instances` | 17,837 | 48 | 101 | 71 | helpers 6,134; `rm-game-watch` 6,037; pipeline tick 5,126 (ArchSmall's Mods, for the scan) | **yes: the ArchSmall game reads its install, Mods and saves** | **stay** |
| `metronome` | 2,286 | 2,394 | 254 | 3,504 | `rm-metronome` 5,380; `rm-metronome-sense` 3,058 | no | **move** |
| `ops_watch` | 2,690 | 1,192 | 0 | 1,050 | `rm-metronome-sense` 2,778; `rm-metronome` 1,415; `rm-deadman` 416 | the digest, through the Conductor | **move** |
| `waitalive` | 941 | 22 | 3,025 | 33 | helper waits | no | **move** |
| `switching_plan` | 1,617 | 36 | 102 | 12 | pipeline tick 702; account-plan 540 | no | **move** |
| `rimmandrake` itself (loose files) | 0 | 126 | 160 | 1,078 | the metronome units; status page | some (logs) | **stay** until each file is named |
| `conductor` | 287 | 352 | 41 | 389 | status page 755 (writes the page and the phone images); the Conductor window polls `conductor\log.md` with a bash loop every 20 s (not in the census) | **yes: the status page and the Conductor log** | **stay** |
| `wrapup` | 520 | 1 | 13 | 0 | `rm-metronome-sense` 470 | no | **move** |
| `account_usage` | 516 | 8 | 0 | 4 | pipeline tick 150; account-plan 84 | no | **move** |
| `evidence` | 300 | 153 | 0 | 1 | `rm-metronome-sense` 450 | the evidence of a look, sometimes `[guess ~50%]` | **stay** |
| `scratch` | 310 | 4 | 0 | 4 | pipeline tick 103; status page 81 | **yes: two Windows-side programs (C# or PowerShell) name it** | **stay** |
| `artpipe` | 222 | 8 | 66 | 10 | `rm-artpipe-idle-fill` 276 | art sheets he looks at `[guess ~50%]` | **stay** |
| `streams` | 111 | 14 | 0 | 5 | `rm-metronome` 84; stream collect 36 | no | **move** |
| `showings`, `cards`, `Transient` | under 100 each | | | | | **yes: his look** | **stay** |
| `build` | 12 | 12 | 28,071 | 62 | the FlowWorks certificate reruns (a C# selftest build folder: 27,675 listings) | **yes: the Windows `dotnet` build reads and writes it** | **stay** |

Off this folder, for scale: the Steam folder on `C:` had 192,593 opens an hour (the pipeline tick's installed-mod scan
126,309, cut by 44% in `ef1b3319b9`; helpers 53,386). It must stay where the game is. `D:\ClaudeWork\backups` had
41,971 listings an hour from `lodestar-sync` (not a RimMandrake program).

The full tables, with subfolders and every user: the census report on Archmagi, `D:\ClaudeWork\scratch\read_census_20261128\report.md`.

## What a move would save, and how

- The cost per call, measured on 2026-11-28 at load 6: an open and read on `D:` 1.4 to 5.5 ms (Archmagi; 3.2 ms on
  SteveDesktop), on the Linux drive 0.012 ms; a stat 0.56 ms; a mkdir of a folder that exists 0.30 ms.
- So the moved folders' opens of that hour (about 600,000 in `dispatcher`, `testq`, `metronome`, `ops_watch` and the
  small folders) cost about 14 to 55 minutes of wall time an hour, spread over the timers `[guess ~60%]`: the count is
  measured, the cost per open is a range of spot readings. After the three fixes above, about 230,000 of them are gone.
- A symbolic link on `D:` that points into the Linux drive is not the way: an open through it cost 2.0 ms against 3.2 ms
  straight on `D:` (SteveDesktop, 300 files, load 0.5), because the path walk still crosses to Windows. The programs
  must name the Linux path.
- The programs find these folders by environment variables (`RM_DISPATCHER_STATE`, `RM_OPS_WATCH_DIR`,
  `RM_MATURATION_DISPATCH_DIR` and others) with `/mnt/d/ClaudeWork/rimmandrake/...` as the default, and 124 Python files
  outside the selftests name that path in their own text. So a move is one migration per folder, made with the timers
  stopped: copy, switch the default and the environment, then remove the old folder. It is not one setting.
- Windows reads a Linux file through `\\wsl.localhost\Ubuntu\...` in about 7 ms (PowerShell on SteveDesktop, 50 reads),
  while WSL runs. When WSL is down, a moved file cannot be read from Windows.

## Decided: what moves and what stays

A delegated call (evidence-for-ask), 2026-11-28: the folder pick is not one of his five acts, so it is taken here, and he
is told in his digest. He may change it.

**Nothing moves now.** After the three fixes above, what the drive still costs each run is small against the risk of
moving the pipeline's live state (47 Python files outside the selftests name these folders on `D:`, on two machines,
with about 40 timers writing them every minute). From the census counts (after removing what the fixes removed) and the
cost of one open (1.4 to 5.5 ms) and one stat (0.56 ms), each an estimate `[guess ~60%]`:

| run | opens on D: per run | what they cost | the run |
|---|---:|---|---|
| pipeline tick | about 1,000 (778 work-bundle files), and about 4,000 stats of run records | about 4 to 8 s | 52 s median |
| test lane tick (`testq-tick`) | about 6,300 (the `testq\done` jobs) | about 9 to 35 s | 359 s median, 324 s of it CPU |
| status page | about 840 | about 1 to 5 s | 30 s median |

So the larger causes are elsewhere: the CPU work of the test lane tick and of the pipeline tick's Stage 6 relation, and
the readers that read the same files again on every run (`testq-tick` reads every `done` job each run; the tick and the
page each read all 778 work-bundle files). Those are the causes to fix first, as his card of 2026-11-26 picked. This run
files no item for them: each costs a few seconds a run, and the largest, the test lane tick's CPU, is about 0.8 of a
core.

If a later census shows the drive as the largest remaining cost of a run, the folders that would move are those marked
**move** in the table above, one folder per change, each with its programs given the Linux path (a link keeps most of
the cost) and its writers paused while it is copied. `instances`, `conductor`, `build`, `scratch` and the folders of his
look stay on `D:` in any case: a Windows program or he reads them.

## What he may still want to change

- If he wants the move now anyway: Backblaze runs on Archmagi and reads its drives (`load_users.md`). Whether it backs
  up `D:\ClaudeWork` and the WSL disk image is UNMEASURED, and so is the large file that it hashes at 114 MB/s. A move
  can change what is backed up, and his backup coverage is his.
- He reads some of these files from Windows (the Conductor log, the status page, the briefs). A moved file stays
  readable at `\\wsl.localhost\Ubuntu\home\mandrake\...` while WSL runs (about 7 ms a read, PowerShell on
  SteveDesktop).
- Nothing else here asks for him: the fixes above were made without a question.

## What this page cannot say

- One hour of one machine. SteveDesktop has its own `D:\ClaudeWork\rimmandrake` with its own readers; it was not
  counted. Its reads per open cost the same (3.2 ms).
- The census counts calls, not bytes, and not the stat calls.
- The pipeline tick's "after" includes new work that came with the fixes. Its wall is watched by `tick_peak_accept.py`
  (the item `RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG`); no item is filed for the rest of its CPU work.
