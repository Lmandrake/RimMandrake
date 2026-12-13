# What spent Codex's week between Fri Dec 11 8 PM and Sat Dec 12 4 PM, and why the 25% line did not hold

Written Sun Dec 13 2026 by the direct line RIMMANDRAKE_FIND_WHAT_SPENT_CODEX_WEEK_LINE_DID_NOT_HOLD. Read-only: no code and no setting
changed. All times are Pacific (PST). The user's question (11:20 AM Dec 13): "You used up all the CODEX, so fast, so much... why? I
thought we kept some of that in reserve. There must have been a miscommunication on when it resets?"

Every number carries MEASURED, ESTIMATE or UNMEASURED and its source. Two kinds of unit are used:
- **points**: percent of the Codex week. MEASURED from the `rate_limits.primary.used_percent` field that every `token_count` event of every
  Codex session records (`~/.codex/sessions/**/rollout-*.jsonl` on Archmagi and on SteveDesktop; both machines use one Codex account).
  The meter is an integer, and two machines show it up to one point apart for a few seconds.
- **Mw** (weighted tokens): uncached input + 0.1 x cached input + output, summed from the same `token_count` events (`last_token_usage`).
  The 0.1 weight is an ESTIMATE of mine. The check that it is usable: the window before the line crossed gives 0.26 points per Mw
  (290 Mw, 75 points) and the window after gives 0.24 (91 Mw, 22 points). So **points per job = Mw x 0.25 is an ESTIMATE**, good to about
  +-15% for a group and worse for one small job.

## The five answers in short

1. **What spent it.** 381 Mw (ESTIMATE 95 points; the meter says 96, MEASURED) from 8:01 PM Dec 11 to 4:00 PM Dec 12:
   autobuild builds 188 Mw (49%), of which ONE job (`AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT`, 13 h, with 3 Codex subagents it started
   itself) was 171 Mw (45% of the whole burn); the 17 standard-scan fix jobs 86 Mw (23%); fresh reads 63 Mw (17%); FlowWorks install and redraw
   jobs 36 Mw (9%); all others 7 Mw (2%).
2. **Which line was in force.** The 25% line, every hour of Dec 12. `codex.T29` ("use codex until 0% left") ended at the reset of
   Dec 9 11:40 PM, as its text says; it was never in force on Dec 12. The reset-day drain did not apply (150 h or more to the reset).
3. **Launches after 25% at 12:19 PM.** No Codex whole job started after 11:57 AM. What started or resumed after: 16 new fresh-read threads
   on SteveDesktop (gate never asked), 1 subagent that a running job started itself, and 4 thaws of frozen jobs by a hand loop
   (14:37, 14:38, 14:39, 14:55; gate never asked). 17 jobs were already running at 12:19 and kept spending.
4. **The early reset of 8:01 PM Dec 11.** No program record names a cause. The one record of a cause is the user's own word at
   11:26 AM Dec 13, in the ledger and in plan rev 35: "I have applied a reset to that CODEX account, but I have no more resets left."
   The meter moved at 20:00:37 Dec 11 (57 points used to 0, new reset exactly 7 days later). Which of the user's acts that word covers
   is NOT READ; a second reset happened on Dec 13 about 11:26 AM (plan rev 37 text).
5. **The fault.** The leave line is read once, when a job starts, and nothing counts or stops what the jobs already running still
   spend: 17 scan-fix jobs launched between 10:06 and 11:57 AM each read "over the line" (22 points of headroom at the first), and all ran on
   through the line with two older long jobs. Smallest change: freeze the running Codex jobs when the plan answers LINE (section 5).

## 1. Which jobs spent it

Where the records are (all read for this page):
- **Per-job record of a whole job**: `~/rm/runs/conductor_jobs/<id>/{run.json,spend.json,done.json,events.jsonl}` on each machine
  (written by `src/RimMandrake/rimflow/whole_jobs.py`). It names the item, the unit `rm-codex-job-<id>`, the start, and (spend.json) the
  meter reading at launch. 79 records in the window, 57 on Archmagi and 22 on SteveDesktop, Codex and Gemini together.
- **Every Codex call, whoever started it**: `~/.codex/state_5.sqlite` table `threads` and the rollouts under `~/.codex/sessions/`, one set
  per machine (Dispatch's door `gpt_door.py` uses `~/.codex`; `codex_lane.py` and `fresh_read_beside.py` call `codex exec` into the same
  home). This is the only record that holds fresh reads, subagents and image jobs. The `tokens_used` column of `threads` is a lifetime total
  of the thread and cannot be put in a time window; the rollouts can.
- **Starts and ends with their launcher**: `/mnt/d/ClaudeWork/rimmandrake/dispatcher/route_journal.jsonl`. In the window it holds 22
  Codex starts, all SteveDesktop, `launch_source` whole_jobs. The 35 or so Archmagi starts are NOT READ there (no Archmagi rows found);
  they come from `conductor_jobs` instead. `launch_source` does not tell a Dispatch-step launch from a Conductor hand launch.
- **Refusals at the line**: `/mnt/d/ClaudeWork/rimmandrake/ops_watch/codex_refusals.jsonl`. One row in the window: `gpt_consult`
  at 1:09 PM Dec 12, "16% left, at or under its 25% line". No other caller was refused, because no other caller asked after 12:19 PM.
- **The plan and its history**: Archmagi `~/.local/state/rimmandrake/account_plan/history.jsonl` (SteveDesktop's copy is empty).
- **The meter**: `D:\ClaudeWork\augur\dashboard\account_history.jsonl` (646 Codex rows in the window; a gap of 2.2 h at 7:13 to 9:25 AM
  Dec 12 and one of 1.7 h at 5:27 to 7:06 AM; the rollouts have no such gap).

### By launcher (Mw MEASURED; points ESTIMATE = Mw x 0.25)

| launcher | Mw all | points | Mw before 12:19 | Mw 12:19 to 16:00 | after 14:37 |
|---|---|---|---|---|---|
| autobuild builds of LeaningScrub (the Dispatch step, build_provider=codex) | 188 | 47 | 160 | 28 | 2 |
| of which `AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT` | 171 | 43 | 142 | 28 | 2 |
| 17 standard-scan fix jobs (tickets filed 9:48 AM by the Conductor, the user's order "For those that got less than that, go ahead and fix them now.") | 86 | 21 | 50 | 36 | 9 |
| fresh reads (`fresh_reader.py`, all on SteveDesktop after 12:19) | 63 | 16 | 48 | 15 | 4 |
| FlowWorks install and redraw whole jobs | 36 | 9 | 24 | 11 | 4 |
| other whole jobs (red-seen proofs, find, rehome, green) | 6 | 2 | 6 | 0 | 0 |
| image jobs (artpipe through `gpt_door.py`), consults | 1 | 0 | 1 | 0 | 0 |
| **all** | **381** | **95** | **290** | **91** | **19** |

The Conductor's hand loop of this window (`/home/mandrake/thaw_scanfix.sh`, log `/home/mandrake/thaw_scanfix.log`) spends nothing
itself; it resumed frozen scan jobs.

### By job (whole jobs with a record; start and end are from `run.json` and `spend.json`; "used" is the meter at launch, from spend.json, MEASURED)

An end time can be much later than the work: the 12 scan jobs were frozen by `systemctl --user freeze` for the disk study from about
12:40 PM to the thaws (the rollouts show active scan jobs falling from 14 at 12:30 to 8 at 1:00 PM to 1 at 1:30 PM).

| item | host | launcher | start | end | used at launch | Mw | points | Mw after 12:19 |
|---|---|---|---|---|---|---|---|---|
| AUTOBUILD_LEANINGSCRUB_FORTY_BARS_LEFT | Archm | Dispatch step (autobuild) | Fri 11 20:05 | Fri 11 20:47 | 0.0% | 2.9 | 1 | 0.0 |
| AUTOBUILD_LEANINGSCRUB_THIRTYTHREE_BARS_LEFT | Steve | Dispatch step (autobuild) | Fri 11 21:25 | Fri 11 22:13 | 2.0% | 2.6 | 1 | 0.0 |
| AUTOBUILD_LEANINGSCRUB_TWENTYFIVE_BARS_LEFT | Archm | Dispatch step (autobuild) | Fri 11 22:23 | Fri 11 22:55 | 3.0% | 2.3 | 1 | 0.0 |
| PROVE_PYRELANDS_T_ALLOWLIST_RED_SEEN_OWED | Steve | whole job (red-seen / find / fix) | Fri 11 22:40 | Fri 11 22:55 | 4.0% | 0.8 | 0 | 0.0 |
| AUTOBUILD_LEANINGSCRUB_FOURTEEN_BARS_LEFT | Archm | Dispatch step (autobuild) | Fri 11 23:08 | Fri 11 23:37 | 5.0% | 1.9 | 0 | 0.0 |
| AUTOBUILD_LEANINGSCRUB_NINE_BARS_LEFT | Archm | Dispatch step (autobuild) | Fri 11 23:48 | Sat 12 01:19 | 6.0% | 5.1 | 1 | 0.0 |
| REHOME_STARWARS_ART_BORROWED_ACROSS_TIERS | Archm | whole job (red-seen / find / fix) | Fri 11 23:55 | Sat 12 00:06 | 6.0% | 0.6 | 0 | 0.0 |
| AUTOBUILD_LEANINGSCRUB_FIVE_BARS_LEFT | Archm | Dispatch step (autobuild) | Sat 12 01:27 | Sat 12 02:00 | 9.0% | 2.5 | 1 | 0.0 |
| PROVE_DIRECTSUN_T_TREE_CROWNS_RED_SEEN_OWED | Steve | whole job (red-seen / find / fix) | Sat 12 01:59 | Sat 12 02:14 | 10.0% | 0.8 | 0 | 0.0 |
| AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT | Archm | Dispatch step (autobuild) | Sat 12 02:09 | Sat 12 15:11 | 11.0% | 170.6 | 43 | 28.2 |
| GREEN_GIMMESOMESLACK_T_WIRE_JOBS_OFFLINE_RED_DECIDER | Steve | whole job (red-seen / find / fix) | Sat 12 04:06 | Sat 12 04:36 | 22.0% | 1.8 | 0 | 0.0 |
| FIND_RUN_END_LEFT_NO_HANDOFF_RECORD | Archm | whole job (red-seen / find / fix) | Sat 12 06:47 | Sat 12 07:06 | 33.0% | 1.2 | 0 | 0.0 |
| PROVE_EXPLOSIVEKNOCKBACK_T_RED_SEEN_OWED_RUN_FOUR | Steve | whole job (red-seen / find / fix) | Sat 12 07:04 | Sat 12 07:13 | 27.0% | 0.6 | 0 | 0.0 |
| REDRAW_FLOWWORKS_LOOKS_ROUND_TWO_BY_HIS_CARD | Archm | whole job (FlowWorks card) | Sat 12 08:25 | Sat 12 09:31 | 41.0% | 8.7 | 2 | 0.0 |
| INSTALL_FLOWWORKS_LOOKS_HE_PICKED_BY_CARD | Archm | whole job (FlowWorks card) | Sat 12 08:25 | Sat 12 17:09 | 41.0% | 27.1 | 7 | 11.4 |
| FIX_STANDARD_SCAN_FINDINGS_OF_RUN_END_WAKE | Steve | Conductor-ordered scan fixes | Sat 12 10:06 | Sat 12 11:32 | 52.0% | 2.1 | 1 | 0.0 |
| FIX_STANDARD_SCAN_FINDINGS_OF_ACCOUNT_PLAN | Steve | Conductor-ordered scan fixes | Sat 12 10:06 | Sat 12 15:16 | 53.0% | 8.0 | 2 | 2.4 |
| FIX_STANDARD_SCAN_FINDINGS_OF_MATURATION_NOW | Steve | Conductor-ordered scan fixes | Sat 12 10:07 | Sat 12 15:14 | 53.0% | 10.0 | 2 | 5.3 |
| FIX_STANDARD_SCAN_FINDINGS_OF_SEAT_SYNC | Steve | Conductor-ordered scan fixes | Sat 12 10:07 | Sat 12 12:13 | 53.0% | 4.8 | 1 | 0.0 |
| FIX_STANDARD_SCAN_FINDINGS_OF_TIP_CHECK | Steve | Conductor-ordered scan fixes | Sat 12 10:09 | Sat 12 15:12 | 53.0% | 8.0 | 2 | 2.9 |
| FIX_STANDARD_SCAN_FINDINGS_OF_BUILD_MATCH | Steve | Conductor-ordered scan fixes | Sat 12 10:12 | Sat 12 12:31 | 54.0% | 4.9 | 1 | 0.4 |
| FIX_STANDARD_SCAN_FINDINGS_OF_LIST_DISPATCH | Steve | Conductor-ordered scan fixes | Sat 12 10:18 | Sat 12 15:15 | 54.0% | 5.4 | 1 | 1.1 |
| FIX_STANDARD_SCAN_FINDINGS_OF_VERIFIED_POINTER | Steve | Conductor-ordered scan fixes | Sat 12 10:32 | Sat 12 11:52 | 57.0% | 2.8 | 1 | 0.0 |
| FIX_STANDARD_SCAN_FINDINGS_OF_CONTROL_SETTINGS | Steve | Conductor-ordered scan fixes | Sat 12 10:33 | Sat 12 15:15 | 58.0% | 5.7 | 1 | 2.4 |
| FIX_STANDARD_SCAN_FINDINGS_OF_LIST_EFFECT | Steve | Conductor-ordered scan fixes | Sat 12 10:40 | Sat 12 15:11 | 58.0% | 4.8 | 1 | 2.0 |
| FIX_STANDARD_SCAN_FINDINGS_OF_MODEL | Steve | Conductor-ordered scan fixes | Sat 12 10:42 | Sat 12 14:54 | 59.0% | 6.4 | 2 | 3.8 |
| FIX_STANDARD_SCAN_FINDINGS_OF_ROLE_LAUNCH | Steve | Conductor-ordered scan fixes | Sat 12 10:47 | Sat 12 15:15 | 59.0% | 5.6 | 1 | 2.4 |
| FIX_STANDARD_SCAN_FINDINGS_OF_FRESH_READER | Steve | Conductor-ordered scan fixes | Sat 12 11:21 | Sat 12 15:19 | 65.0% | 5.2 | 1 | 3.8 |
| FIX_STANDARD_SCAN_FINDINGS_OF_WORK_ROUTER | Steve | Conductor-ordered scan fixes | Sat 12 11:39 | Sat 12 15:10 | 67.0% | 4.7 | 1 | 3.2 |
| FIX_STANDARD_SCAN_FINDINGS_OF_GEMINI_LANE | Steve | Conductor-ordered scan fixes | Sat 12 11:54 | Sat 12 15:17 | 70.0% | 2.7 | 1 | 2.3 |
| FIX_STANDARD_SCAN_FINDINGS_OF_REPORT_CARDS | Steve | Conductor-ordered scan fixes | Sat 12 11:55 | Sat 12 15:11 | 71.0% | 2.4 | 1 | 1.8 |
| FIX_STANDARD_SCAN_FINDINGS_OF_VISIT_FIRST | Steve | Conductor-ordered scan fixes | Sat 12 11:57 | Sat 12 15:15 | 71.0% | 2.9 | 1 | 2.4 |

Small jobs before 8 PM Dec 11 are outside the window and left out. Jobs of Gemini are not counted here.

## 2. Which line was in force

Replay: plan rev 34 (the plan from Dec 11 8:20 PM to Dec 13 11:26 AM, from Archmagi's `history.jsonl`) read through the shipped
`account_plan.rule_of` with the meter's own `left` and `resets_at` (readings from the rollouts), at the moments of the table and at every second hour of Dec 12
(MEASURED by replay, my command in the Method section):

| moment | step in force | line | reset-day drain |
|---|---|---|---|
| Dec 9 12:00 PM and 11:00 PM | `codex.T29` | 0% | yes at 11:00 PM |
| Dec 10 12:10 AM, after the natural reset of Dec 9 11:40 PM | `codex` | 25% | no |
| Dec 10 12:00 PM to Dec 11 7:00 PM | `codex` | 25% | no |
| Dec 11 8:00:20 PM (20 s before the meter moved) | `codex.T29` for 17 s | 0% | no |
| Dec 11 8:00:50 PM and every hour of Dec 12 | `codex` | 25% | no |

- **T29 ended at the reset of Dec 9**, as its text says. `account_plan.first_reset_after` (`src/RimMandrake/Utils/account_plan.py` line 262)
  gives Wed Dec 9 11:40:13 PM under the reset that the meter named then, and Fri Dec 11 8:00:37 PM under the moved reset. Both are
  before Dec 12. So the 0% drain the user ordered on Dec 8 did not run on Dec 12.
- **The 25% line held as a launch gate**: every launch of Dec 12 saw "over its line". The latest launch (11:57 AM) read 71% used, 29% left
  (MEASURED, `spend.json` of `RIMMANDRAKE_FIX_STANDARD_SCAN_FINDINGS_OF_VISIT_FIRST`). The meter first read 75% used (25% left)
  at 12:18:41 PM (rollout) and 25 left at 12:20 PM (Augur).
- **Why people believed T29 was in force.** `./acct plan` prints "(ENDED)" only for a step with a calendar `ends` (account_plan.py
  line 2838), never for a step that "ends at the reset of codex" (line 2839). The plan therefore lists T29 with no ENDED mark today, in spite of a
  reset that ended it. Operations read it as standing in eight alarm notes (ledger: 11:18 PM Dec 11; 5:04 AM, 9:22 AM, 12:38 PM, 1:40 PM and 4:42 PM
  Dec 12; 6:12 AM and 6:51 AM Dec 13); the note of 2:40 PM Dec 12 alone read it right ("the earlier use-until-empty step, which ended at that reset"): "plan step codex.T29 ... is draining it on purpose". Each time the note ended "Fix: none, not worth
  the touch". Three of them (12:38 PM, 1:40 PM, 4:42 PM) say that T29 and the 25% line disagree and leave it to the Conductor. The 25% line
  was the true rule; the notes were wrong about T29 and so wrote the burn off as ordered.
- The hour of Dec 12 by hour of the meter (MEASURED, rollouts): used 39% at 8:00 AM, 46 at 9, 52 at 10, 61 at 11, 71 at 12, 83 at 1 PM, 90 at 2,
  94 at 3, 96 at 4. 9 to 12 points an hour from 9 AM to 1 PM.

## 3. Launches after Codex passed 25% at 12:19 PM

Threads whose first event is after 12:19 PM on Dec 12 (state_5.sqlite of both machines): 16 fresh reads and 1 subagent. No `rm-codex-job`
unit started after 11:57 AM (conductor_jobs on both machines).

| what | count | when | spend after 12:19 | what let it through |
|---|---|---|---|---|
| fresh reads (`fresh_reader.py` through `fresh_read_beside.codex_call`, cwd `.../fresh_reads/room`), all on SteveDesktop | 16 new (12:30 PM to 3:04 PM), 18 active |  | 15 Mw, about 4 points | the gate was never asked. The router is off on SteveDesktop by design, `route_fresh_read` returned the Codex route with no question, and `codex_call` runs `codex exec` outside `agent_runner.quota_gate` and outside the one Codex door. Found and fixed by the Troubleshooter at 5:28 AM Dec 13 (commit `51d8cda298`, test `an-unbound-route-still-obeys-the-accounts-leave-line`). That fix does not put `codex_call` through the door (the commit says so). |
| subagent `/root/...` inside `AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT` | 1 (12:21 PM) | | in the job's 28 Mw | a running Codex job started it. The whole-job brief (`run_codex_job.py` RULES_WHOLE) says "You may start more Codex runs yourself (codex exec) for parts that run in parallel". No gate. That job started 3 subagents at 2:12 AM; the 4 of them used 171 Mw. |
| thaws of frozen scan-fix jobs by `thaw_scanfix.sh` | 4 (2:37, 2:38, 2:39, 2:55 PM) | | 9 Mw after 2:37 PM, about 2 points | the script asks only "fewer than 2 live Codex jobs" and "disk stall under 20%". It never asks `./acct can-use codex`. Its purpose was a wind-down (the user's disk order), which a frozen job cannot do. |
| jobs already running at 12:19 PM | 17 | started 2:09 AM to 11:57 AM | 76 Mw (84% of the spend after 12:19) | nothing was asked again. The gate in `codex_lane.work` (`gate()`, line 2843) and the check in `whole_jobs` (line 270, `CL.share(CL.read_advice())`) run once, at the job's start. |

The two long jobs (ONE_BARS_LEFT launched 2:09 AM at 11% used, FlowWorks INSTALL launched 8:25 AM at 41% used) ended at 3:11 PM and 5:09 PM.
Fresh reads did not stop there. From 3:05 PM Dec 12 to 5:27 AM Dec 13, 17 more fresh-read threads started (meter at 94% to 99% used).
From 6:10 to 11:14 AM Dec 13, 9 more started, after the fix `51d8cda298` landed at 5:28 AM. Whether those 9 asked the gate: NOT READ.
The commit says that a run already started keeps the old copy of its clone until it syncs.

Operations at 12:38 PM already wrote the true state: "the standing ruling stops only NEW jobs".

## 4. The early reset of Fri Dec 11 8:01 PM

- MEASURED: the rollout of session 01a26865 (Archmagi) read 57% used and reset Wed Dec 16 11:40 PM until 8:00 PM, and at 8:00:42 PM read 0% used and
  reset Fri Dec 18 8:00:37 PM. SteveDesktop sessions kept the old reading for about 40 more seconds. Augur rows read 43% left at 8:00 PM
  and 100% left, reset Dec 18 8:00 PM, at 8:01 PM. A meter that refunds 57 points in one second, 5 days 3 h 40 min before the natural reset of Dec 16 11:40 PM, and
  moves the next reset to exactly 7 days after that second (Dec 18 8:00:37 PM, 1 day 20 h 20 min later than before), is not the natural weekly roll; the natural reset was Dec 9 11:40 PM (rollout: used 0, reset Dec 16 11:40 PM, 11:40 PM Dec 9).
- Cause: no program record, no ticket and no ledger note of Dec 11 or 12 names a cause. The one record is the user's: ledger
  `OWNER.jsonl`, plan rev 35, 11:26 AM Dec 13, `--owner-said` "I have applied a reset to that CODEX account, but I have no more resets
  left. Please do not allow CODEX to be fully consumed like this when other resources remain." The Conductor's `--why` in the same rev
  says the plan "still stood in the plan after two resets" (Dec 11 8:00 PM and Dec 13 about 11:26 AM). Whether the word of the user
  was the cause of the 8:00:37 PM reset exactly: NOT READ (no record of the click). The timing to the second and the user's word agree.
- A second, smaller oddity: on Dec 10 at 12:11:17 PM one Archmagi session read "0% used, reset 12:11:11" for one event while
  every other reading said 17%; Augur has no such row. Read as a fresh-session placeholder, ESTIMATE; no effect.
- Effect that matters to the user's question: the early reset gave the pipeline a new, full week at 8:01 PM Dec 11 with no
  command to the plan (the plan reads the meter), so the plan spent the refund by its normal rule, with no knowledge that the user had
  paid for it with his reset. Nothing in the plan, the lanes or the alarm distinguishes "a refunded week" from "a fresh week".
- Today (Dec 13, 11:3x AM): `./acct can-use codex` on SteveDesktop reads "0% left" and on Archmagi "100% left" in the same minute, so a
  second per-machine stale meter is live now (the Conductor's new schedule is reading the week). Not examined further here.

## 5. The fault and the smallest change

**The form of the fault, in one sentence.** The Codex leave line is checked once, at the start of each job, against the meter reading
of that moment, and nothing counts the points that jobs already running will still burn or stops a running job at the line, so a
burst of launches at 53% to 71% used became 22 more points past the line, and three callers (fresh reads, a
job's own subagents, a thaw loop) did not ask at all.

Evidence that this is the form and not one bad launch: 17 jobs launched at 10:06 AM to 11:57 AM, each reading "over its 25% line"; the
meter rose 9 to 12 points an hour; the line crossed at 12:18:41 PM; the same jobs, plus FlowWorks INSTALL and ONE_BARS_LEFT, spent 76 Mw (about 19
points) after the crossing.

**The smallest change that stops it** (not made here): when the account plan answers LINE for Codex, freeze every running
`rm-codex-job-*` unit, and thaw them when the plan answers OK. File: `src/RimMandrake/rimflow/codex_lane.py`, in `step()` (line 1802,
the step the Dispatch tick already runs with the Codex advice in hand), using the freeze and thaw calls that
`src/RimMandrake/rimflow/waiting_starts.py` already holds (lines 260 to 281, `systemctl --user freeze|thaw`, ownership kept so a crash
leaves a unit that can be thawed). Evidence that a freeze stops the spend (MEASURED, rollouts): the 17 scan jobs spent 17.2 Mw in the half hour from 12:30 PM, 4.6 Mw from 1:00 PM and
0.2 Mw from 1:30 PM, after the Conductor froze them at about 12:40 PM for the disk study. The danger guarded: spending the user's 25% reserve (CLAUDE.md, Codex leave line).

Three smaller faults the same data shows, each its own ticket's work, none needed for the fix above:
1. `./acct plan` shows no ENDED for a step that ends at a reset (`src/RimMandrake/Utils/account_plan.py` line 2838 to 2840). The missing mark led
   Operations to eight wrong "the plan ordered this" notes. Change: print "(ENDED)" when `first_reset_after(ends_at_reset_of, from)`
   is at or before now.
2. The `RUNWAY_LOW:codex.runway` alarm had eight runs and no actuator: each run's rule is "not worth the touch", and the alarm text says
   the plan ordered the drain. The alarm is not wired to the freeze above.
3. `fresh_read_beside.codex_call` and `thaw_scanfix.sh` still start or resume Codex work with no `can-use` ask. The first is named in the
   commit message of `51d8cda298`; the second is a hand script (one file in the home folder, now stopped).

### What was NOT read

- NOT READ: which of the two ways (the Dispatch step's tick versus the Conductor's hand launch through `whole_jobs.py`) started each of
  the 17 scan fix jobs. `run.json` has no launcher field, the ledger has no `spawn` event for them, and the route journal's
  `launch_source` says only `whole_jobs`. Both paths run the same check at launch.
- NOT READ: Archmagi's route journal; Archmagi starts come from `conductor_jobs` only.
- UNMEASURED: Codex image-generation cost. Image jobs write no `token_count` rows of note (1 Mw), and the 0.25 points per Mw fit
  holds without them, so they are small or not in the meter.
- ESTIMATE only: every "points" figure of a group or a job. The meter integer limits a single job's reading.

## Method (to repeat)

Scripts are in `D:\ClaudeWork\scratch` (`codex_threads.py`, `extract_events.py`, `attrib.py`, `jobs_dump.py`); they read
`state_5.sqlite` read-only on both machines (Archmagi through `ssh mandrake@archmagi-wsl`), merge the `token_count` events by time, assign each
event to its root thread (a subagent counts for its parent), and group by the first user message and working folder. The plan replay
imports `account_plan` from this clone and feeds `rule_of` the plan of rev 34 with the meter's own readings.
