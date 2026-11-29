# The Dispatcher and the two pipeline ticks, 7 days: what was lost, what waited, what was fixed

Item `RIMMANDRAKE_GRILL_DISPATCHER_AND_TICKS_LAUNCH_LATENCY_AND_LOSSES`. Window: 2026-11-22 12:30 AM PST to 2026-11-29
12:30 AM PST. Written 2026-11-29 about 2:45 AM PST. Each number is MEASURED unless its row says ESTIMATE or UNMEASURED.
The scripts and raw extracts are in `D:\ClaudeWork\scratch\dispatcher_grill\` (not kept for good).

## 1. One line

Of 1,479 launch attempts, 227 gave nothing (15%). A ready ticket waited a median of 0 s (it launched at the first tick
that saw it ready). The worst ticket wait was 52.0 h. A ready mod stage waited a median of 120 s, and its worst wait
was 4.0 h. Separately, 23 runs on SteveDesktop that succeeded were read as "no result", and their tickets ran again.

## 2. The seven measurements

### 2.1 Launches that gave nothing

| who launched | attempts | gave nothing | causes (count) |
|---|---|---|---|
| detached runs (every caller: ticket lane, Maturation Pipeline, Conductor, landers) | 1,094 started (13 still live at the count) | 31 | killed by `pipe stop --kill` 10 (deliberate); killed with no result 11; the CLI exited with no result 4; timed out 1; refused at start by control 2 (deliberate); no end on record 3 |
| Dispatcher roles (Operations, Conductor, Designer) | 264 | 75 | **its clone's `./sync` refused, 38**; control OFF on DirectSun 22 (the owner's hold); failed with no result and no stderr 4; other failures after launch (an API error, the coverage judge, a stop) 7; `Argument list too long` 3 (fixed 2026-11-27 by the prompt-by-file page); `Cannot allocate memory` 1 |
| ticket lane launches that never started | 121 (115 of them on 2026-11-26) | 121 | refused at SteveDesktop's bundle sort 73; account steven draining 26; "not a ledger item" on SteveDesktop's clone 18; clone held 2; a traceback 1; other 1 |
| total | 1,479 | 227 | |

The three largest causes: SteveDesktop bundle launches that never started (121, nearly all on one day, none since
2026-11-27 but 1); role runs that ended at their clone's `./sync` refusal (38, all from 2026-11-23 10:58 AM to 11-24
10:26 AM PST); deliberate holds and stops by the owner or the Conductor (34).

A loss that the table does not show: 26 ticket-lane runs on SteveDesktop were read by Archmagi as UNCLASSED ("status
finished, result None"). 23 of them had ended "success (exited 0)" on the host. The lane held each ticket at
`system_wait` and launched it again (for example `OPS_MATURATION_MOD_STALLED_KHOT_RRON`: three runs, two of them
read as nothing).

| what I did | sha |
|---|---|
| A role run whose unit ended at its own `./sync` refusal is recorded with 0 tokens (it was counted at its full budget, 38 x 360k to 480k), and it raises `role:<name>:not_running` with the refusal text (it raised a plain `role:<name>:failed`). When the refusal is the untracked-file kind, the reap parks those files in `<clone>/.git/rm-untracked-parked-*` and the next `./sync` passes. Then the scheduled slot that the void run used is due again. Promises in `design/specs/2026-11-19-role-clone-level/boundary.md` 0.3.0, tests in `selftest_role_clone_level.py`, red on main and green on the fix; a planted fault (tokens not zeroed) went red. | `e3d695070d`, `e293d274c0`, polish `e217b61de3` |
| `failure_class.of_run` reads a SteveDesktop run's own end (`host_end`). Promise `a-remote-run-reads-its-hosts-end` in `design/specs/2026-11-23-one-failure-classifier/boundary.md` 0.2.0, red on main, green on the fix. Live reading 2:38 AM PST: all 121 finished SteveDesktop records read ENDED (116) or KILLED (5), none UNCLASSED. | `5f864e44a8` |

Fresh readers filed: `RIMMANDRAKE_READ_FIX_E293D274C0_WITH_FRESH_EYES`, `RIMMANDRAKE_READ_FIX_5F864E44A8_WITH_FRESH_EYES`.

### 2.2 Wait from ready to launched

Ready means the lane's own row said the ticket waited only for room (slots, load, pool, account, bundle hold, chain
limit, a launch that did not start). Waits for a design, a date, a hold or a walk are not counted here.

| | launches | median | 90th percentile | worst |
|---|---|---|---|---|
| tickets (list lane) | 588 | 0 s (342 launched at the first tick that saw them ready) | 4.0 h | 52.0 h |
| mod stages (Maturation tick) | 164 | 120 s | 34 min | 4.0 h |

The ten worst ticket waits:

| wait | ticket | gate that held it (ticks) | room at that time |
|---|---|---|---|
| 52.0 h | RIMMANDRAKE_GIVE_ONE_MOD_A_DIGEST_HOOK_SO_A_DIRTY_RESET_CAN_SHOW | chain_stop 282 | Archmagi under its line 42 of 53 h; SteveDesktop 0.6 of 6 live |
| 35.7 h | RIMMANDRAKE_STEADY_FIRST_PASS_CALIBRATION_SELFTEST_READS_REAL_PICTURES | chain_stop 182 | 27 of 36 h; 0.7 of 6 |
| 35.3 h | RIMMANDRAKE_FIND_RAND_DRAWS_PARTING_RUNS_EVEN_STEP | chain_stop 182 | 27 of 36 h; 0.7 of 6 |
| 26.1 h | RIMMANDRAKE_FIX_STAGE_MAKE_WHEN_TERRAIN_DOES_NOT_READ_BACK_ON_NEW_TILE | chain_stop 140 | 18 of 27 h; 0.4 of 6 |
| 17.8 h | RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED | chain_stop 89, slots_full 12 | 17 of 19 h; 0.9 of 6 |
| 14.4 h | RIMMANDRAKE_READ_ART_CANON_BUNDLE_FIXES_WITH_FRESH_EYES | chain_stop 87 | 7 of 15 h; 0.9 of 6 |
| 13.9 h | RIMMANDRAKE_PLANT_WEEKLY_NEED_20261129_WATCHED_FROM_OUTSIDE | slots_full 81 (before the spare-room rule) | 12 of 15 h; 0.0 of 6 |
| 13.4 h | RIMMANDRAKE_REWRITE_SKILL_TELEMETRY | slots_full 78 (same) | 12 of 15 h; 0.0 of 6 |
| 13.4 h | RIMMANDRAKE_READ_SHAPE_STAGE_CODE_FRESH_MAKER_COULD_NOT_LAUNCH | slots_full 78 (same) | 11 of 14 h; 0.0 of 6 |
| 13.3 h | RIMMANDRAKE_SHOW_HIM_TWO_FACING_SETS_INSTALLED_OVER_HIS_KEEPS | chain_stop 62, slots_full 12 | 13 of 14 h; 1.2 of 6 |

The ten worst mod waits were all on 2026-11-22 to 24: `steward_spent` (FlowWorks 4.0 h, ExplosiveKnockback 3.1 h,
Pyrelands 2.3 h), `bridge_held` and `driver_busy` (up to 2.9 h), `slots_full` (GimmeSomeSlack 2.7 h), `ceiling`
(FlowWorks 1.7 h), `fixer_spent` (Pyrelands 1.5 h). Archmagi was under its line in 1 to 3 of those hours each.

What I did: nothing in code. `chain_stop` is the owner's no-loops condition (`max_chain_depth`, 2026-11-14), and
`conductor_stops.py` tells the Conductor of each such ticket. See the OBVIOUS ANSWER lines on the item.

### 2.3 Placement

Archmagi's load is the 1-minute load average from `E:\telemetry\inbox\wsl\wsl_*.jsonl` (169 of 169 hours read). The
lane's line on Archmagi is 28 (2 per core on 14 cores). SteveDesktop has no load reading on record (UNMEASURED); its
line is its 6 lane slots, so its load here is its live detached runs from Archmagi's run records.

| day | hours Archmagi mean load at or over 28 | of them, SteveDesktop under 3 live runs | hours SteveDesktop under 3 live |
|---|---|---|---|
| 11-22 | 2 | 2 | 24 of 24 |
| 11-23 | 6 | 6 | 24 of 24 |
| 11-24 | 8 | 7 | 19 of 24 |
| 11-25 | 2 | 2 | 22 of 24 |
| 11-26 | 8 | 8 | 23 of 24 |
| 11-27 | 9 | 9 | 24 of 24 |
| 11-28 | 1 | 1 | 24 of 24 |
| total | 36 | 35 | 160 of 169 |

In those 35 hours the lane held 243 ticket-hours at `slots_full` or `machine_load`. Its rows name why SteveDesktop did
not take them: SteveDesktop takes no mod work (53 rows), its slots or placed launches (36), its disk (14), Archmagi-only
tools (6), a game need (2). The load came mostly from mod work, which only Archmagi takes.

Games idle with checks owed (ops_watch series): the Archmagi games together had a mod check owed with no driver for 30
min or more in 5 hours (worst 204 min), and an in-game visit owed with no driver in 3 hours. Steve1 and Steve2 sat idle
with takeable checks for 30 min or more in 16 hours (worst 825 min). Per game on Archmagi (ArchBig, ArchSmall
apart): UNMEASURED, the series does not split them. SteveDesktop's lane is `RIMMANDRAKE_JOIN_STEVE_LANE_IDLE_ITEMS_SEVEN_EACH_WAIT_ALONE`.

What I did: nothing in code; no line or slot count changes (brief). OBVIOUS ANSWER line on the item.

### 2.4 Tick health

From the user journal of each unit, 7 days.

| tick | runs | wall median / p90 / max | memory peak median / max (limit) | runs at the limit | runs that swapped over 100 MB | failed runs |
|---|---|---|---|---|---|---|
| Maturation (`rm-maturation-dispatch`, every 60 s after the last) | 7,242 | 58 s / 134 s / 998 s | 550 MB / 1 GB (1 GB) | 678 (222 on 11-27, 279 on 11-28) | 911 | 3 |
| Workshop list lane (`rm-list-dispatch`, every 10 min) | 831 | 157 s / 414 s / 3,833 s (11-26 4:56 PM) | 2 GB / 2 GB (2 GB) | 575 (every run of 11-27 and 11-28) | 228; a swapping tick took about 2x as long | 10 (all `KeyError: 'model'`, 11-26 1:10 to 4:40 AM, fixed since) |
| Metronome beat, which runs the Dispatcher's tick (`rm-metronome`) | 8,704 | 6 s / 20 s / 360 s | 161 MB / 1 GB (1 GB) | 215 | 164 | 0 |
| Dispatcher tick steps (`tick_steps.jsonl`) | 4,329 | 5.2 s / - / 350.7 s | - | - | - | - |

No kernel OOM kill hit a tick unit in the window (59 kills, all in helper scopes and harness scopes). No timer stopped:
the longest gap between two starts was 17 min (Maturation) and 64 min (list lane), each a long tick. The Dispatcher's
`owed_sources` step was killed by its tick budget 418 times and passed 10 times until it was retired on 2026-11-23
(`e27539d743`).

A dry list tick, profiled at 2:04 AM PST: 63 s wall, 630 MB resident in the tick's own process. The largest costs are the
outcome checks (`check_once`, 17.6 s, four in parallel, each a child process), reading every run record (`_runs`,
13.3 s over about 12,000 files), `list_effect` (8.3 s) and `visit_first` (5.6 s). Each check child adds its memory to the
2 GB group, which is the likely cause of the swapping. The Maturation tick's memory belongs to
`RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG` (Codex lane); I did not repeat it.

What I did: nothing in code (no cut that is cheap and safe was found in one pass). OBVIOUS ANSWER line on the item.

### 2.5 The role schedule

| role | scheduled | what happened |
|---|---|---|
| Operations, 07:30 and 19:30 | 14 slots | 3 launched as slots. 11 were covered by an alarm or incident run that started within 2 h before the slot (designed). Two covering runs ended at the `./sync` refusal (11-23 19:30, 11-24 07:30), so those slots had no working run. |
| Conductor checks, 08:00 and 20:00 | 14 slots | 13 launched within 12 min. 11-24 08:00 was missed: it waits for a finished Operations slot run, and that slot was covered by a sync-refused run. |
| Designer | on demand | 38 launched; 22 refused by the owner's hold on DirectSun; 3 `Argument list too long` (fixed 11-27); 8 failed after launch. |

What I did: the fix in 2.1 also gives the slot back when the park repaired the clone (`e293d274c0`).

### 2.6 Slots

| what held ready tickets at `slots_full` | hours | of them, Archmagi mean load under 28 |
|---|---|---|
| the slot count alone (`max_live` 2, before the spare-room rule) | 29 | 20 (11-23 4 AM to 11-24 7 AM; 135 tickets) |
| the load estimate (load plus 2 per recent launch) reached the line | 20 | 15 |
| the load could not be read | 3 | 3 |
| other | 7 | 4 |

Since 2026-11-24 the lane counts spare room under the load line past its own slots, so the slot count alone no longer
holds work. SteveDesktop reached its 6 slots in 1 hour of 169. What I did: nothing; OBVIOUS ANSWER line on the item.

### 2.7 Seat restarts of the Conductor window

188 restart requests: 184 at the hard context limit (400,000 tokens), 4 by handoff, goodbye or his switch.

| outcome | count |
|---|---|
| relaunched | 44 |
| cancelled by a helper's completion notice (`task-notification`) | 78 |
| cancelled by an attachment record | 21 |
| cancelled by new input in the window | 38 |
| other cancels and superseded | 7 |

Holds before a restart (one hold can name several causes; 365 holds): grace 187, a background command still running
144, a queued prompt not delivered 42, a helper alive 12, no boundary yet 6, the quiet window 4, the bridge lock 2.
Every hard-limit episode ended with a relaunch: 44 episodes, median 27 min from the first request, worst 207 min
(11-24), peak context 521,918 tokens. What I did: nothing in code (the cancel rule protects a turn in
progress); OBVIOUS ANSWER line on the item.

## 3. Judgement

The Dispatcher and the two ticks mostly work: ready work starts at the first tick that sees it, the ticks run on
time, and no timer stopped. The faults are in how a failure is read and repaired, not in starting work:

- A system failure that repeats was not repaired by any program. One untracked file stopped every Operations and
  Conductor run for 24 h. The runs were charged at their budget and alarmed only as "failed". Fixed.
- A result that existed was not seen. Runs on SteveDesktop succeeded, and Archmagi relaunched their tickets. Fixed.
- SteveDesktop sat under half its slots in 160 of 169 hours, and Archmagi was over its line in 35 of them. The cause is
  the work that SteveDesktop may take (no mod work), not its slot count.
- The ticket lane tick is heavy: 2 GB at every tick for two days, a quarter of its ticks swap, and a slow tick delays
  its next launch by minutes. This is cost and delay, not loss.
- The chain limit holds a ticket until a hand clears it: four tickets waited 26 to 52 h with room free.

What must change next, in this order: let SteveDesktop take the offline part of mod work (the Conductor's call); cut
the list tick's check and record-reading cost; make the Conductor's clear of a `chain_stop` ticket faster (a program
can judge it); defer, not cancel, a hard-limit restart on a helper's notice.

## 4. Not looked at

- SteveDesktop's load by hour: no reading is kept (UNMEASURED). Its live runs from Archmagi's records stand in for it.
- ArchBig and ArchSmall idle hours apart: the series counts them together.
- Runs that SteveDesktop's own lanes start (its test lane): not in Archmagi's records.
- Why a lane run ended "success" with its check still failing and no note (17 tickets `stopped`): the work's quality,
  not the Dispatcher's; not read.
- The cost of a Conductor window running past its hard limit, in weighted tokens: UNMEASURED.
