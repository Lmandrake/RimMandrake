# Operations, seven days (2026-11-22 to 2026-11-29): what it missed, what rang false

Item: `RIMMANDRAKE_GRILL_OPERATIONS_SEVEN_DAYS_MISSES_AND_FALSE_ALARMS`. Read 12:38 AM to 2:00 AM PST 2026-11-29.
Sources: `D:\ClaudeWork\rimmandrake\ops_watch\` (`alarms_log.jsonl`, `told.jsonl`, `series\*.jsonl`, `status.json`),
the ledger shards, the `rm-deadman` and timer journals, `D:\ClaudeWork\rimmandrake\testq\done\`,
`D:\ClaudeWork\rimmandrake\dispatcher\roles\rm-role-operations-*`, `./pipe log -n 80`, and the tickets that the owner
and the Conductor filed in the window.

## 1. The count

Of 12 real failures, Operations saw 2 first. It saw a third in 4 min, but sent it to itself while its own runs were dead. Of 35 alarm kinds that rang (151 crossings), 24 were true, 10 were false
and 1 was not judged; 24 kinds led to a code repair (14 true ones fixed at their cause, and the reader of all 10 false
ones). This run built 3 fixes: `6274149298`, `69fa8db6e5` and `e5faaf8db8`.

## 2a. List A: real failures, from evidence that Operations did not write

"First" means an alarm or an Operations note named the failure before a person did.

| failure | first evidence | first alarm | first? | what was done |
|---|---|---|---|---|
| FlowWorks in-game visit 14 owed 6 to 8 bridge checks; a spent Stage 6 ceiling held its run; ArchBig and ArchSmall free | visit opened 4:48 PM PST 11-27 | `INGAME_VISIT_NO_DRIVER` 3:47 PM PST 11-28 (23 h); the Conductor found it at 2:17 PM | no | **69fa8db6e5**: `maturation.ingame_visit_stuck_h`, alarm `OPS_INGAME_VISIT_NO_PROGRESS` over 4 h. The no-driver clock restarted every time any run touched the mod; `maturation.paused` read 0 all day. It rings 4 h after the visit's last check ran; when that was on 11-27 is UNMEASURED (no history of `ran_in_visit` is kept). The tick's RAISE FIRST line is `RIMMANDRAKE_RAISE_SPENT_STAGE_CEILING_FREE_GAME_SAT_IDLE` |
| SteveDesktop's both-games promise dead (`steve_both_busy.json`, 6 h) | last both-busy 2:44 AM PST 11-28 | none: `rm-deadman` read it kept in every sweep until it was reclosed 10:14 PM | no | **6274149298**: `testq-tick.timer` restarted every 0.5 to 4 h, and `deadman_check.just_restarted` excused every stale reading under a restart. A restart now excuses only a reading that was fresh at the restart. The promise itself was replaced by `b405476e63` (another run) |
| Operations dark 23 h: 26 launches died at the clone sync ("untracked file where upstream adds a different file") | 11:01 AM PST 11-23 | incident `roles-20261123190118` in 4 min, but its reader was Operations | alarm yes, a person no: the Conductor's rung after 6.6 h, his after 13 h | **e5faaf8db8**: the incident read "sane" by quiet 2 min after each failure and climbed only when a failure fell on a due tick. An unacked event incident now climbs at its own minute. The launch side is `e3d695070d` (Dispatcher grill) |
| Both machines idle beside about 40 startable tickets (bundle hold) | 7:45 PM PST 11-28 | none existed | no, the owner saw it | `9f4de3ba0c` (another run, 2 h later): `maturation.list_idle_room_held`, live, MEASURED 0 |
| The ticket lane started none of 62 items at load 4 | 6:00 PM PST 11-25 | none | no | Room gates are now read by `9f4de3ba0c`. Waits that name the Conductor are not: obstacle, `list_dispatch.py` is held tonight by `RIMMANDRAKE_REMOVE_FILER_GRACE_WINDOW_TICKETS_WAITED_A_DAY` |
| SteveDesktop idle while Workshop tickets waited | 11-26 (ticket 10:58 PM PST 11-25) | none | no | now read by `list_idle_room` (a free SteveDesktop slot counts) |
| The ticket lane's 24 h grace window held a window's tickets | UNMEASURED (found by hand 11-28) | none | no | The cause is removed by `RIMMANDRAKE_REMOVE_FILER_GRACE_WINDOW_TICKETS_WAITED_A_DAY` (its run holds the files). No detector built: once the wait is gone, nothing is left for it to read |
| ArchSmall, Steve1 and Steve2 idle while visit 14 ran 40 checks one by one on ArchBig | 7:55 PM PST 11-28 | none | no | owned by `RIMMANDRAKE_SPREAD_VISIT_CHECKS_THREE_GAMES_IDLE_ONE_DRIVES_FORTY` (its run holds the work) |
| Dispatch tick at its 1 GB limit | two launching ticks 11-27; the Conductor by hand 7:27 AM PST 11-28 | none | no | The reading `maturation.tick_peak_mb` was built 9:16 AM 11-28. It read three new launching ticks at 1024 MB (5:30 PM, 5:47 PM, 11:46 PM PST 11-28), verdict fails, and no alarm reads it. Evidence put on `RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG` (`0afe9d2ee4`); its own close promise is the detector, so no second ticket for one fault |
| Account status SOFT after his reset of system | 12:05 AM PST 11-29 | none | not an Operations miss | It lasted about 8 min, under one Operations pass; the meter readings in `series\accounts.jsonl` were fresh (5 % at 12:05, 100 % at 12:12:59). Fixed in the account plan by `RIMMANDRAKE_READ_ACCOUNT_LEVEL_AT_ONCE_AFTER_RESET_SOFT_HELD_STARTS` |
| Explosive Knockback stopped 105 min by a breaker | 11-27 | `MATURATION_PAUSED` 10:10 PM PST 11-26, 50 min before the ticket | **yes** | repaired by its ticket |
| Units failed: `rm-deadman` 5 times, `rm-seat-tidy` 3, `rm-findings-judge` on 11-26, 10 other units | 11-22 to 11-28 | `TIMER_FAILED` each time, within one pass | **yes** | each repaired; `rm-deadman` has not failed since `92a02c2a75`; a repeat of `rm-telemetry-health` (11-24, 11-26) was not traced |

## 2b. List B: every alarm and incident that rang

True means the reading was right about the thing that it reads. Crossings count the seven days.

| alarm | crossings | true? | repaired, or only noted | returned after the repair? |
|---|---|---|---|---|
| TIMER_FAILED | 19 | true (13 units) | each unit fixed; the vv-matrix red was a false class, fixed `616a85a7c5` | see list A, last row |
| CLONE_POOL_BREACH | 11 | mostly false: a live run's clones read as stranded | three reader fixes (`89fa0e7632`, `55a0dde614`, `b55cd2eaf1`), three causes | yes, until `b55cd2eaf1` (12:24 AM 11-29); watch it |
| MATURATION_PAUSED | 9 | true, each a designed stop | dropped "not worth the touch" 11-25 | noise on designed stops, and blind to the 11-28 ceiling (row 1 of list A) |
| NIGHTLY_RED (7 groups) | 8 | true | each fixed by its SELFTEST_FIX item | no |
| SCRATCH_DIRTY_START | 8 | false: lines with no danger | `35c1d817ff` | no |
| SCRATCH_DIRTY_END | 7 | false: drvfs ENOMEM in a read | `7e2ffd5727`, `1d01fa608b` | once (11-28), fixed |
| MATURATION_STALLED | 7 | 5 true, 2 false | false ones fixed `e06fd4e661`, `592f0e71a1` (incident `maturation-20261129061020`, 15 min to the fix) | no |
| UNTRIAGED | 6 | false: rang inside the judge's own wait | `d1cc605a2e`; a real exec-bit fault fixed `d2388dce77` | no |
| DISPATCH_CLONE_BEHIND | 6 | false: a 5 min line on one-tick lag | `254f69e4e5` (line 15 min) | no |
| LIST_GATE_BLIND | 6 | true | `005c7d8db2`, `b200cceda8` | 6 times in 2 days, then held |
| STEVE_IDLE_TAKEABLE | 5 | false while the owner paused the lane | `b382fc340a` | no |
| SEAT_CLONE_DIRT | 5 | true | `c0e592b855` + guard `d2388dce77` | no |
| WRAPUP_DEBRIS | 5 | true | closed with repair twice; now a banded program route | no |
| RUNWAY_LOW codex | 5 | not judged: Operations-only, no item, its notes not read | none | 5 times |
| STEVE_INCIDENT_UNCLAIMED | 5 | true: filler and steward race | `ce3daded9b` | no |
| SCRATCH_OUTSIDE_BLIND | 4 | false: ENOMEM read as blind | `59aad62301`, `4de19a86b9` | once (11-28), fixed |
| SCRATCH_OUTSIDE_CAP | 4 | false: young clones of live runs | `3ec202a27a` | no |
| RUNWAY_LOW lukas | 3 | true (lukas reached 1 %) | the plan drains it on purpose; program route | no |
| RUNWAY_LOW steven loan | 3 | false: a planned drain | target retired `5af67a214e` | no |
| WHEA_BLIND | 3 | true: a lost WSL launch | `e114391c42` | no |
| SEATS_BLIND, STEVE_SEATS, GAME_HEALTH, MATURATION_IDLE, ROOT_GROWER | 2, 2, 2, 1, 1 | true | self-healed or a slot wait; dropped with evidence | no |
| RUNWAY_LOW system, FLEET_STOP_NEAR | 2, 1 | true | his reset of system at 12:12 AM PST 11-29 (his act); they clear after 4 clear passes | open now, clearing |
| MATURATION_HAND_ACT, QUEUE_STALLED | 2, 2 | true | closed by the Conductor's act (fold), `80268a7572` | no |
| INGAME_VISIT_NO_DRIVER | 2 | 1 true, 1 false (a live rerun read as no driver) | `c06651542e`, `5ffa7dc502` | no; but blind to visit 14 for 23 h (list A) |
| SENSE_FAMILIES_BLIND, STEVE_INVALID_SHARE, CONTROL_GHOST_RUNS, SCRATCH_EXPIRY_DOWN, VV_MATRIX_RED | 1 each | SENSE false (ENOMEM), the rest true | `71729d9ddb`, `150c7616f7`, `2e75229fcb`, `43f9c28585`, `44a6a5cc72` | no |
| incident `accounts-20261123022952` | open 6 days, rung 3, 19 revisits | true | the repair was his reset; it closes on its readings | standing danger; its revisits now ride a trigger line |
| incident `roles-20261129040848` | 1 | true: one ENOMEM in a sweep | acked in 2 min, self-healed; closes on 7 h of quiet by design | no |
| steward items `STEVE_LANE_UNSTICK_*` | about 20 items | IDLEEMPTY (empty lane) and PAUSED (his order) false; STALEHEARTBEAT false | PAUSED `f2fcad584f`, STALEHEARTBEAT fixed; the seven IDLEEMPTY items are `RIMMANDRAKE_JOIN_STEVE_LANE_IDLE_ITEMS_SEVEN_EACH_WAIT_ALONE` | IDLEEMPTY yes, owned by that run |

Operations runs: 142 launches in 7 days. 113 left a result; classed by words in the result text, 47 fixed something, 21 filed, 45 only noted. 29 left an
empty record, and 26 of those are the sync refusal of 11-23/24 above.

## 3. Judgement

Operations is good at what it reads, and slow where nothing reads. A reading that crosses is answered: most alarms
were true, most false ones were repaired within a day, and only CLONE_POOL_BREACH came back after a repair. But the
failures that cost the most this week rang no alarm: work that stopped while every reading was green. Each of them was
found by the owner or the Conductor first, after 2 to 23 hours.

The causes, and what must change:

- **A clock that any activity resets cannot see a stall.** The no-driver clock and the stall classifier count "something
  is running on the mod" as progress. A detector must read progress itself: a check done, a ticket started. Built for
  the in-game visit (`69fa8db6e5`); the same rule is owed by any new "waiting" reading.
- **An excuse must be bounded by the thing it excuses.** The deadman's restart pardon and the incident's quiet "sane"
  each let a stale or failing state read as fine for as long as the excuse kept renewing. Both are fixed
  (`6274149298`, `e5faaf8db8`).
- **The reader of an incident must not be the thing that failed.** When Operations could not launch, its own incident
  waited for Operations. The incident now climbs at its own minute.
- **Operations looked for news only in its readings.** The role file now tells the 19:30 run to read the Conductor's
  hand acts and ask which reading should have seen each one, and to repair a blind collector in the run, not file it
  (`src/RimMandrake/rimflow/roles/operations.md`, the running check, steps 2 and 3).
- **A reading with no alarm tells nobody.** `maturation.tick_peak_mb` reads "fails" since 5:30 PM PST 11-28. Its item's own close
  promise will be its detector; until that item closes, nothing rings.

## 4. Not looked at

- The `RUNWAY_LOW` alarms on codex: Operations-only, with no item. Their notes on `OPERATIONS_MONITOR_ACCOUNTS_OFF_SHARED_TABLE` were not read.
- The detached run records of system deaths (`D:\ClaudeWork\rimmandrake\dispatcher\detached\`). The Dispatcher grill
  (`RIMMANDRAKE_GRILL_DISPATCHER_AND_TICKS_LAUNCH_LATENCY_AND_LOSSES`) owns launch losses.
- The economy pass and its forecasts (graded notes in `memory.md`).
- Whether each of the 45 "only noted" Operations runs should have fixed something. Their results were classed by words
  in their result text, not read one by one.
- SteveDesktop's own deadman sweep (only the Archmagi journal was read).
