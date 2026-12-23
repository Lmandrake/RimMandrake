# Does SteveDesktop hold a fourth game? Readings of 2026-12-14

Line `RIMMANDRAKE_MEASURE_WHETHER_STEVEDESKTOP_HOLDS_A_FOURTH_GAME` (Conductor brief, 2026-12-14). Decision of 2026-12-14: **NO ROOM**,
because Windows memory was short. Decision of 2026-12-22: **ROOM** (the next section); Steve4 is made, and after the
trial of the same evening Steve4 stays open.

## The new readings and the decision of 2026-12-22: ROOM

Line `RIMMANDRAKE_SET_UP_STEVE4_A_FOURTH_GAME_ON_GUARDIAN_OPEN`. The owner, 9:23 PM PST 2026-12-22, to a fourth game on
Guardian: "yes". **Decision: ROOM, by the same rule.** Steve4 is made (`infrastructure/stevedesktop/RUNBOOK.md`, the Steve4 paragraph).

What changed since 2026-12-14: Guardian's `.wslconfig` now gives WSL 28 GB (it took 64 GB), so lever 1 below is done.

Three games up, each held by a run, each with a map loaded and paused [measured with the sampler]:

| time (PST, Dec 22) | Windows free of 127.9 GB | Steve1 | Steve2 | Steve3 | card used / free of 11,264 MiB |
|---|---|---|---|---|---|
| 9:55:12 PM | 70.6 GB | 4.0 GB, 813 MiB | 3.5 GB, 686 MiB | 2.8 GB, 622 MiB | 3,308 / 7,720 |
| 9:55:33 PM | 70.6 GB | 4.0 GB, 813 MiB | 3.5 GB, 686 MiB | 2.8 GB, 622 MiB | 3,307 / 7,720 |

With Steve4 up on the 28-mod minimal list, its map running at top speed, Steve1 starting, and Steve3 between two starts:

| time (PST, Dec 22) | Windows free | Steve1 | Steve2 | Steve4 | card used / free |
|---|---|---|---|---|---|
| 10:07:05 PM | 72.4 GB | 0.4 GB, starting | 3.8 GB, 688 MiB | 3.0 GB, 843 MiB | 2,810 / 8,218 |
| 10:07:28 PM | 72.1 GB | 0.6 GB, starting | 3.8 GB, 688 MiB | 3.0 GB, 843 MiB | 2,824 / 8,204 |

- Windows memory: the rule needs 47.8 GB free (a fourth game of 23.9 GB, then one more). Windows has 70.6 GB. **Room, by 22.8 GB.**
- Graphics memory: a fourth game of 2,050 MiB leaves 5,670 MiB. **Room.**
- Processor: 34% to 50% busy in six 5-second samples, queue 0 to 1. At 9:15 PM the Conductor read 70% to 78%. Part of the
  difference is the launch guards: a guard made by RimMandrake `1e583835b58` or later uses about 0.013 of a core
  (`focus_probe.py guards` on Guardian, 9:54 PM, GREEN), and a guard from before it used 0.3 to 0.7.
- Disk `D:` is the tight part: it holds every game's install and WSL's own disk. While the install of Steve4 was copied,
  the disk was 97% to 100% busy, with 36 to 42 ms for one read.
- The game that grew to 23.9 GB on 2026-12-14 stays possible. The test lane's tick now reads each game's private memory
  every 5 minutes, ends a free game over 16 GB and raises an alarm for a held one
  (`design/specs/2026-11-25-steve-idle-game-stop/boundary.md`).

The readings are in `samples_2026-12-22.jsonl` beside the sampler.

## The trial of 2026-12-22: Steve4 STAYS OPEN

Steve4 opened to the queues at 10:09:45 PM PST 2026-12-22. TheRot's waiting run took it at 10:10 PM with no restart.
**Decision: keep Steve4. The other three games did not slow by a clear margin.** The trial is short: 46 clean
minutes with Steve4 open against 6 hours without it. The jobs were real builder jobs, so each window ran different work.

Speed, from each game's `tps` record (samples of 30 ticks or more; Steve1, Steve2 and Steve3 only) [measured]:

| window (PST, Dec 22) | ms per tick, median: Steve1 / Steve2 / Steve3 | the three together | samples at 0.9 or more of the wanted speed |
|---|---|---|---|
| three games, 4:00 to 10:00 PM | 1.62 / 1.71 / 1.65 | 1.67 | 289 of 317 |
| four games, 10:10 to 10:44 PM | 3.04 / 1.15 / 1.99 | 1.93 | 40 of 53 |
| four games, 11:04 to 11:16 PM | 1.93 / 1.51 / 0.77 | 1.58 | no sample at a fixed speed |

- Spread: with three games, the middle half of the samples lay between 1.17 and 2.38 ms. Of the six four-game
  medians, only Steve1's 3.04 is above that range.
- Steve1's 3.04 is its job, not Steve4: GelatinousSlime read 3.07 ms from 10:00 to 10:03 PM, before Steve4 opened.
- Each mod list against itself: 8 lists ran both before and after. Four were slower (1.15, 1.18, 1.23 and 1.74 times)
  and four were faster (0.74, 0.83, 0.85 and 0.86 times). The geometric mean is 1.03. The 1.74 is GelatinousSlime again.
- The speed ratio is the weak part. Its median stayed at 0.98 (Steve1) and 1.06 (Steve2), but Steve1's lower quarter fell
  from 0.96 to 0.86. Steve3 has no clean sample of the ratio.
- Left out: 10:44 to 11:04 PM. The worker on this line ran 154 tests inside WSL then, the processor was at 100%, and Steve3 ran
  at 0.75 of the wanted speed. Heavy work inside WSL slows the games.

Load time, launch to main menu [measured]:

| game | before: 10% / median / 90% | after: median |
|---|---|---|
| Steve2 | 36 / 44 / 59 s (82 starts) | 39 s (5 starts) |
| Steve3 | 32 / 40 / 52 s (105 starts) | 41 s (5 starts) |
| Steve4 | none | 38 s (6 starts) |

Steve1 has no launch record of the same kind. From its first log line to the menu, its median was 43 s before, and its starts
after took 27 to 47 s. Two of Steve1's starts were bad:

- The start of 10:06 PM stopped inside FlowWorks' patching and never reached the menu; its own run restarted it. Steve4's
  first proof, two clone syncs and a start of Steve3 ran at that moment. One start in 318 failed in the 4 days before. The
  cause is not known (`infrastructure/state/lessons/20261223T062550Z-BENCH-guardian-rimworld-1-7-start-can.md`).
- The start of 10:18 PM took about 175 s, with a gap of 136 s before the first log line. Gaps of 21 to 64 s came 4 times in 196
  starts before Steve4.

Memory and processor with four games up, each held by a run [measured]: at 11:16:24 PM Windows had 66.6 GB free, the games used
3.0, 3.6, 2.9 and 3.2 GB, and the card had 7,055 MiB free. At 11:13 PM the processor was 61% to 66% busy.

To close Steve4 to the queues, on Archmagi: `./pipe off game:Steve4 --why "..." --until "..." --ages-out "..."`. Close it if Steve1, Steve2 and Steve3 together stay over
2.4 ms per tick (the upper quarter with three games) on normal jobs, or if starts that stop become common.

## The decision rule (from the brief)

- Room: after a fourth game of the largest measured size, Windows still has the memory of one more game of that size
  free, and the graphics card has free memory for the fourth game.
- No room: Windows memory or graphics memory is short.
- Between the two: UNDECIDED.

## Readings

SteveDesktop, 1:45 AM to 1:50 AM PST 2026-12-14 [measured]. Three games were up. Steve1 and Steve3 were loaded on a
map from 1:47:23 AM; Steve2 was at the main menu (started 1:45:34 AM). Memory is Windows private bytes
(`Get-Process`), free memory is `Win32_OperatingSystem.FreePhysicalMemory`, graphics memory per game is the Windows
counter `\GPU Process Memory(*)\Dedicated Usage`, card totals are `nvidia-smi.exe`.

| time (PST) | Windows free of 127.9 GB | Steve1 | Steve2 | Steve3 | WSL VM (vmmem) | card used / free of 11,264 MiB |
|---|---|---|---|---|---|---|
| 1:45:51 AM | 24.9 GB | 22.6 GB, 2,050 MiB, on map | 1.4 GB, starting | 2.5 GB, menu | 62.8 GB | 3,802 / 7,226 |
| 1:47:39 AM | 24.3 GB | 22.3 GB, on map | 2.3 GB, menu | 3.5 GB, 878 MiB, map loaded | 62.8 GB | 4,231 / 6,797 |
| 1:48:28 AM | 22.6 GB | 23.9 GB, on map | 2.2 GB, 598 MiB, menu | 3.5 GB, on map | 62.8 GB | 4,231 / 6,797 |
| 1:50:06 AM | 22.8 GB | 23.5 GB, running | 2.2 GB, menu | 3.5 GB, on map | 63.2 GB | 4,231 / 6,797 |

Other readings at 1:45 AM to 1:51 AM PST [measured]:

- Windows processor time 45.5% (mean of six 5-second samples), processor queue 0.2; WSL load 3.7 on 18 CPUs.
- Inside WSL (`free -m`): 5.9 GB used, 53.7 GB page cache, of a 64 GB VM. SteveDesktop has no `.wslconfig`, so the
  WSL VM takes the default cap of half the RAM, and the page cache keeps vmmem at that cap.
- Disk: `C:` 288 GB free; `D:` 9,497 GB free (a fourth instance folder needs 3.2 GB there, the size of
  `instances\c\game`); `~/rmbig` 191 GB free (a runner clone needs 6.7 GB). Disk is no limit.
- Steve1's mod list has 6 mods (its `ModsConfig.xml`). Its session of 12:26 AM ran LeaningScrub visit 1, rehearsal 51.
  The session's managed heap (JawaBench `tps` records, `heapMB`) grew from 841 MB at 12:30 AM to 9,356 MB at 12:52 AM.
  At 1:46 AM it read 16,815 MB. Four of Steve1's seven sessions since 2:00 PM PST 2026-12-13 peaked at 14.4 GiB to 19.9 GiB of managed heap.
  Steve2's 203 recorded sessions peaked at 5.4 GiB at most; Steve3's 12 at 2.9 GiB.

## What a fourth game needs, and the decision

- The largest measured game is Steve1's session: 23.9 GB private, 2,050 MiB of graphics memory. A long session on a
  6-mod list reaches this size, so any game can reach it; the size is not a full-list effect.
- Windows memory: a fourth game of 23.9 GB plus one more game of 23.9 GB needs 47.8 GB free. Windows had 22.6 GB
  free. **Short by 25.2 GB.** A fourth game of that size alone does not fit (22.6 GB is less than 23.9 GB).
- Graphics memory: a fourth game of 2,050 MiB leaves 4,747 MiB free, more than one more game. **Room.**
- Decision: **NO ROOM** (one of the two readings is short, and by more than its whole size, so it is not UNDECIDED).

With a fourth game of the tier-list size instead (3.5 GB, Steve3), Windows would keep 19 GB free, and the fourth game
would fit. The rule of the brief takes the largest measured size, and Steve1 reaches that size several times a day.

## Where room is, if the Conductor wants a fourth game

1. **The WSL VM cap** (the large lever). Linux inside WSL used 5.9 GB; the other 53.7 GB of vmmem is page cache.
   Archmagi runs `memory=28GB` with `autoMemoryReclaim=gradual` in its `.wslconfig`
   (`design/RimMandrake/two_rimworld_instances_2026-11-07.md`). The same file on SteveDesktop
   (`C:\Users\sjlewis\.wslconfig`) would give Windows about 63.2 - 28 = 35 GB back [guess ~70%: the peak Linux use
   under a full build day is not measured here]. Windows free would then be about 58 GB, more than the 47.8 GB the
   rule needs. The file takes effect only at a WSL restart, and a WSL restart ends every run on SteveDesktop
   (`skills/using-stevedesktop/SKILL.md`). The restart is the Conductor's call, at a time when
   `detached_helper.py status` shows no run.
2. **The session growth on Steve1.** A 6-mod session grows by about 0.4 GB of managed heap a minute during scene
   rehearsals. If the cause is a defect of the rehearsal loop or of the bridge, a fix lowers the largest game size
   for every game. The cause is not measured.

After either lever, take the readings again with the sampler below and decide by the same rule; Steve4 is then the
Steve3 route with the letter `d` (`infrastructure/stevedesktop/RUNBOOK.md`, the Steve3 paragraph).

## How to take the readings again

The sampler and its PowerShell reader are in `design/RimMandrake/stevedesktop_fourth_game_2026-12-14/`. On SteveDesktop:
`python3 design/RimMandrake/stevedesktop_fourth_game_2026-12-14/sample.py <count> <gap_s>` appends one JSON line per
reading to `samples.jsonl` beside it (memory, per-game graphics memory, `nvidia-smi`, and each game's state from its
JawaBench `tps` record). The readings of this page are in `samples_2026-12-14.jsonl` there.
