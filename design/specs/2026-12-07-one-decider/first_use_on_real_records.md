# First use of the landed one-decider pieces on real records

Run: detached helper `RIMMANDRAKE_USE_LANDED_DECIDER_PIECES_ON_REAL_RECORDS`, 2026-12-07 22:10 to 23:00 PST, on the Conductor's
order. The user's words that started it, 2026-12-07 about 10:10 PM PST: "Please make sure we're doing what we can, not just
waiting in serial for no reason. Perhaps we can test or investigate the pieces that have already landed?"

Each part has a count, the evidence path and a verdict: `holds`, `breaks: <case>` or `could not look: <cause>`.
Design pages beside this one: `design.md`, `tickets.md`, `job_result_boundary.md`, `route_down_boundary.md`.
Every figure below was read in this run from the file named beside it. The scripts are in the clone `Transient/`
folder of the run and are not kept.

## Part 1. `job_result.py check` on real end records

Records found for the last 3 days (2026-12-04 22:10 PST to 2026-12-07 22:10 PST):

| source | count | written after the template landed (2026-12-07 18:42 PST) |
|---|---|---|
| `/mnt/d/ClaudeWork/rimmandrake/dispatcher/detached/*.out.json`, non-empty, field `result` | 162 | 1 |
| `/home/mandrake/rm/runs/conductor_jobs/*/DONE.md` (Gemini whole jobs) | 39 | 6 |
| `/home/mandrake/rm/runs/conductor_jobs/*/RESULT.md` (Gemini whole jobs) | 6 | 6 |
| clone `Transient/RESULT.md` kept by a bundle | 0 | 0 |

Verdict: **breaks: two faults of the checker, found and fixed (below).** The counts:

- 194 of 207 records were written before the template existed. Every one fails with all 17 keys missing. That is
  expected: no run was asked for the template. These 194 say nothing about the checker.
- 13 records were written after the template: 6 job folders (a `RESULT.md` and a `DONE.md` copy each, 12 files) and the final
  message of 1 detached run. The 6 `DONE.md` copies read the same as their `RESULT.md`, so 7 distinct results.
  - First reading, checker as landed at 18:45 PST (before the Gemini job `PUT_COMPONENT_RECORDS...` added its checks): 5 of 7 pass.
  - Second reading, checker as on main at 22:30 PST (fixed-list, `NOT READ` and binding-language checks added): 0 of 7 pass.
  - Third reading, after the two fixes of this run (`39f136de9c8`): 2 of 7 pass (`7c57c9dc`, `1928df96`).
- Which field fails, third reading: `LANGUAGE SUMMARY` 3 times (sentences of 26 and 27 words; the cap is 25), `LANGUAGE UNTESTED`
  1, `LANGUAGE IF IT BREAKS` 1, and for the final message of the detached run `FREE_GEMINI_SLOTS...`: `UNIT` 2,
  `STAYS GREEN` 1, `LIVE` 1, `FRESH READ` 1, and `PROMISE PAGE`, `CHANGED`, `SWITCH`, `DIFFERENT FROM THE TICKET` missing.

Faults of the checker (the checker was wrong, the record was right), both fixed:

1. `ACCEPTANCE` refused `GREEN at ff2253a7900d970967620aaf04a017fb00d11fe1 (1.103 s; ...)` as "missing GREEN reading with a git SHA".
   The regex was a full match on `GREEN at <sha>`, so one parenthetical note after the sha failed. Record: job `51f76076`.
   Fix: one parenthetical note after the sha is allowed; `GREEN at 1234567 unknown` still fails.
2. Any field that contained the words `COULD NOT LOOK` anywhere was refused as "retired failed-reading wording". Three real
   results quote a tool's output (`./acct status` prints `agy COULD NOT LOOK`), a test name
   (`t_read_marks_absent_field_could_not_look`) or the output of `read`. The writer could only repair by changing a true quote.
   The job that built the checker (`7c57c9dc`) could not pass its own checker. Fix: only a value that starts with the words is a failed reading.
   Tests: `selftest_job_result.py` `t_green_reading_may_carry_a_parenthetical_note` and
   `t_quoted_could_not_look_in_free_text_is_not_a_failed_reading` (red on the parent, green on the fix). Fix sha `39f136de9c8`.

Faults of the record (the checker was right): the detached run's final message holds a shortened block (4 keys missing,
`UNIT` without its promise part, `LIVE` without a command, `FRESH READ: SEALED, one test gap ...` is no path or sha). The same run
said its `Transient/RESULT.md` passed the check, so the file was complete and the final message was not. The long sentences in 4 of 7 results are real
faults of the language rule, not of the checker.

The known gap (`coined_status_value_is_named`, `pronoun_without_subject_is_named`, `not_read_keeps_its_cause`): the 7 real
results hold **no coined `STATUS`** (all 7 use `DONE`, `LEFT OPEN` or `BLOCKED`), **no pronoun fault** (the language check found
0 `[pronoun]` in the 6 `RESULT.md` files) and **no `NOT READ` value** (they were written before it existed). One coined
`FRESH READ` value is real: `SEALED, one test gap found, repaired by the reader` in the detached final message; the scenario
`coined_status_value_is_named` would catch a coined `FRESH READ` as well as a coined `STATUS`.

Not looked at: the Work Desktop's own job folders (they live on the Work Desktop; this clone cannot read them: no path to that disk).

## Part 2. Route down on the 110 voided Gemini jobs

Evidence: `/mnt/d/ClaudeWork/rimmandrake/dispatcher/list_dispatch/codex_lane/jobs/*/result.json` (466 job folders, 150 with state
`void`).

Fact that differs from the brief: the 110 voids with `[Errno 2] No such file or directory: 'agy'` fall on **2026-12-01 (25),
2026-12-02 (25) and 2026-12-06 (60)**, not on 12-06 and 12-07. The last one is 12-06 20:27 PST. The cause was a unit `PATH` without
`~/.local/bin`; `gemini_lane.agy_exe()` (commit `48100fc71fd`, 12-06 20:00 PST) finds the program by its full path, and no void of
this kind has happened since.

Method: the real `gemini_lane.run`, `control.mark_route_down`, `control.probe_marked_routes` and `work_router.plan` ran against
a fake clock, a temporary control store and a counting alarm. Each of the 110 failures was started at its real time (field `at`). The
program's presence was modelled three ways, because the logs do not say when `agy` came back:
`tight` (missing from the first to the last failure of each run of failures, back right after), `instant` (missing for the
minute around each failure only), and `loose` (missing until the next real start that ran).

| model | marks and alarms | failed starts | starts the mark saves | successful starts held back |
|---|---|---|---|---|
| tight | 3 (one for each of the 3 runs of failures), 3 cleared by the probe | 3 | **107 of 110** | 0 |
| loose | 3 and 3 | 3 | 107 of 110 | 6 (model contradicts the logs: those starts ran) |
| instant (worst case: the probe passes while starts fail) | 44 and 44 | 44 | 66 of 110 | 1 |

Verdict: **holds** under `tight`: the route is marked down once for each outage, one alarm rings, the probe reopens it, and the
mark would have saved 107 of the 110 starts. `instant` shows the one way it breaks: when the probe and the start do not find the program the same
way, the mark flaps and rings one alarm for each flap. Both now use the same lookup (`agy_exe` and `control._default_program`).

Faults found in this part, both fixed or named:

1. **The switch was off in the live store.** `./pipe settings router.route_marks` read `MISSING`, so `route_marks_enabled()` returned
   `(False, COULD NOT LOOK ... SettingMissing)` and no lane marked or read any route. The boundary page says "shipped ON". The step
   `router-route-marks` had not been migrated live. Fix: `control_settings.py migrate router-route-marks`, 22:24 PST, act
   `ct_000813` (`router.route_marks = true`). Undo: `./pipe set router.route_marks false --why "..."`. A check that every shipped
   setting has a row in the live store does not exist: `control_settings.py census` reads the working tree and never opens the store, and read "no unmoved keys ..."
   while the setting was missing. One occurrence; no guard added (one mistake is not evidence).
2. **A clone failure classified as a missing program.** Two real jobs (outside reviews, 12-02) ended
   `no scratch clone: ... fatal: cannot create directory at '.claude': No such file or directory`.
   `classify_route_failure` read this as `missing_program` (`.claude` matched the program `claude`, and the generic words
   `no such file or directory` matched any harness). Through `codex_lane` line 1494 that result would mark Archmagi `agy` down and ring a false alarm.
   Fix: `control.py` (commit `b52219215a3`), test `selftest_route_down.py::t_a_failed_scratch_clone_never_marks_a_route`.
   After the fix all 150 real voids classify as 110 `missing_program` and 40 not a route failure.

## Part 3. The router's plan against today's real placements

`router.binds` is off (`./pipe settings router.binds`, `false`, set 2026-12-07 17:26 PST). Evidence: the snapshot of
22:27 PST (`work_router.py snapshot`), `/mnt/d/ClaudeWork/rimmandrake/router/plan_log.jsonl` (137 cycles, 11:05 to 22:25 PST,
5 minutes apart) and the 161 runs in the snapshot (23:35 PST 12-06 to 22:25 PST 12-07).

Agreement tool (`work_router.py agreement`, run with the real log): 162 launches, **0 agree**, 1 provider differs, 7 planned to wait, 154 with no plan before.
The 154 hide a lot: 108 launches came before the log began (11:05 PST). Of the 52 launches after it:

| class | count | what it was |
|---|---|---|
| plan said wait, the lane launched | 9 | Gemini on Archmagi: 3 at 17:53 PST, 4 at 21:55 PST, 2 at 22:25 PST |
| plan and lane differ in provider | 1 | `RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_3D45A512E91E`: plan Claude on SteveDesktop for 4 cycles; the lane started Gemini on Archmagi at 18:25 PST |
| item never in any plan row | 40 | direct-line helpers (this run among them), outside reviews, quiet scans, items started between two plan cycles |
| item in the log only after the launch | 2 | `RIMMANDRAKE_SHOW_ACCOUNT_PLAN_THE_WAITING_WORK` |

Verdicts:

- Present queue (6 offers at 22:27 PST): the plan gives **no route to any of the 6**, each with a plain reason: `OPS_SCRATCH_OUTSIDE_READING_RESTORE_WLTC`,
  `OPS_SENSE_FAMILY_READING_RESTORE_XAOE` and `RIMMANDRAKE_FIX_LOOK_SCOPING_UNTOUCHED_PASSED_ITEMS` (the Work Desktop worker holds them: an open take in
  `claims.jsonl`), the two `AUTOBUILD` tickets (a Stage 3 build: no ticket lane starts it), and
  `RIMMANDRAKE_DRAIN_ROOT_CLAUDE_MD_BACK_TO_RULE_LINES` (an owed act). The lanes started none of the 6. **holds.**
- **breaks: the plan placed 4 tickets that the lanes rightly held, for 8.5 hours.** From 11:05 PST to 19:35 PST (93 cycles) the plan placed `DRAIN_ROOT_CLAUDE_MD`
  and `FIX_LOOK_SCOPING` on Claude/SteveDesktop, and from 15:30 and 15:40 PST to 19:35 PST `OPS_SCRATCH_OUTSIDE_READING_RESTORE_WLTC` and
  `OPS_SENSE_FAMILY_READING_RESTORE_XAOE`. The Work Desktop worker held three of them by an open take (`FIX_LOOK_SCOPING` since 07:56 PST,
  `OPS_SCRATCH...` since 15:19 PST, `OPS_SENSE...` since 15:25 PST); the fourth is an owed act. With `router.binds` on, the router would have started a Claude run on
  tickets that a Gemini worker already held (the duplicate start that the design set out to prevent). The lane was right. The cause was repaired by `9230c973b8a`
  (18:06 PST, the lanes' holds are plan waits); the live plan showed it only from 19:35 PST. Why the plan page ran the older code for 1.5 hours: could not look (the page unit's clone was not read).
  Before `router.binds` goes on, confirm the page unit runs the landed code.
- **breaks: the plan places a read-only read on Claude where the lane starts Gemini.** `READ_OUTSIDE_REVIEW_CODE_3D45A512E91E` at 18:25 PST. `work_router._route_offer`
  never reads the setting `ticket_lane.codex_lane.gemini_first` (true) and sends a read to Gemini only when the ticket's model is Sonnet-class or unset. The lane was right: the user
  ruled at 17:53 PST "You are authorized to burn all of Gemini", and `steven` had only 4 points above its line at 22:20 PST. One case in 52 launches.
- **could not look: whether each of the 9 "plan said wait" launches was right.** `record_plan` keeps only item, machine, provider and account, not the reason (`why`).
  The 4 launches at 21:55 PST followed the slot fix of that hour (`FREE_GEMINI_SLOTS_HELD_BY_ENDED_JOBS`) and were right; the other 5 cannot be judged from the log.
  Fault named in the ticket below.

Faults found, not fixed here (a live Gemini run holds `work_router.py`: `RIMMANDRAKE_ROUTER_NAMES_MODEL_AND_EFFORT_STEP_TWO`):

1. `record_plan` does not keep `why`. The failing test case (not landed, it would be red):
   build a snapshot with one offer that has `lane_hold`, call `work_router.record_plan(snapshot, path)`, and assert that the one written row has the key `why` with the text of the hold. Today
   the row has 4 keys. Ticket: `RIMMANDRAKE_KEEP_REASON_IN_ROUTER_PLAN_LOG_ROWS`.
2. `work_router._route_offer` does not read `gemini_first` for read-only offers (the case above). Added to the same ticket, as the second promise.

## Part 4. The baseline of four numbers (ticket `RIMMANDRAKE_TAKE_THE_BASELINE_OF_FOUR_NUMBERS_FROM_THE`)

Taken 2026-12-07 22:30 PST, before `router.binds` goes on. Days are Pacific days; 12-07 is the day so far (ends 22:30 PST). Sources
in the "source" column. A definition that the logs allow, not the only possible one, is named in each row.

| number | 12-04 | 12-05 | 12-06 | 12-07 | source and definition |
|---|---|---|---|---|---|
| hand dispatches per day | 20 | 10 | 13 | 24 | `dispatcher/detached/rm-detached-*.json` with field `conductor_text` (the Conductor wrote the brief). Upper bound: runs with no lane marker (`next_act_owner` not `list_dispatch` or `quiet_scan`, no `RM_WORK_BUNDLE`): 61, 48, 54, 39 |
| jobs landed at the first start | 0 of 1 | 4 of 6 | 21 of 41 | 36 of 97 | `list_dispatch/codex_lane/jobs`: starts that reached a provider, and the first job of an item whose outcome check holds. 12-06 and 12-07 count 70 and 9 further jobs voided before a provider ran (agy missing, no clone, load) |
| idle hours with work waiting | not logged | not logged | not logged | 7.6 of 11.3 hours | `router/plan_log.jsonl`: cycles where the plan placed a ticket on a route and none of the placed tickets started within 5 minutes. 7.6 hours are the 4 tickets of part 3 that the plan placed wrongly; the real figure is lower. The log began 11:05 PST on 12-07 |
| run ends that reached the Conductor | 17 | 134 | 76 | 67 | `dispatcher/run_end_classes.jsonl`, class `read`. Class `quiet`: 14, 36, 34, 31 |

Two cautions for whoever reads the baseline later: the third number is contaminated by the plan's wrong placements and must be taken again from a plan log that holds `why`;
the second number counts jobs, not items, and the whole-job lanes changed their start rules during the day (the 17:53 PST order).

## Part 5. The router simulation for one simulated day on the present queue

`router_sim.py` (landed) replays event lists; it has no `day` command (`RIMMANDRAKE_ADAPT_ROUTER_SIMULATION_TO_NEW_SHAPES` is still queued on the Work Desktop).
I built one day by hand with the real `Simulation`: the 6 offers of 22:27 PST filed, the meters of 22:20 PST (steven 34%, system 1%, lukas 1%, codex 19%),
Archmagi with Gemini, a plan every 10 minutes for 144 steps, a start for each placed row, each run closed after 30 minutes.

| variant | starts | plan reads | what happened |
|---|---|---|---|
| 6 present tickets, the sim as landed | **0** | 144 `Gemini` and 720 `wait` | each cycle plans one ticket to Gemini; `pickup` answers `Gemini quota unknown` 144 times |
| 6 tickets, Gemini allowed one at a time (`pilot=True`) | 1 | 1 `Gemini`, 720 `wait` | `DRAIN_ROOT_CLAUDE_MD` starts once; the other 5 wait the whole day |
| 18 tickets (6 and 12 plain), `pilot=True` | 13 | 325 `Gemini`, 312 `Gemini pilot occupied` | one Gemini start at a time; the 12 plain tickets wait 40 minutes each in turn |

Prediction for the next day on the present queue: at most 1 start from the 6; every other ticket waits with its reason, because the sim has the same plan rules
as `work_router.plan` and the six offers wait for the Work Desktop, Stage 3 and an owed act. New tickets start one at a time on Archmagi Gemini.

Verdict: **breaks: the simulation does not match 2026-12-07.** The mismatch: **`Simulation.pickup` still holds the Gemini shared pilot of 2026-12-01**
(`pool == "agy"` needs `ticket.pilot` and refuses a second Gemini run with `Gemini pilot occupied`). On 12-07 the real lanes ran 97 Gemini jobs, with 8 to 12 live at once. The simulated day also
starts from `AP.first_plan()` (the 2026-12-01 account plan, not the live plan with the steven line, the agy line of 12-07 17:53 PST and the Codex line), and it has no Work Desktop takes, so it cannot model
the four wrongly placed tickets of part 3. No fix here: `RIMMANDRAKE_ADAPT_ROUTER_SIMULATION_TO_NEW_SHAPES` (queued, Work Desktop) is the home; a note with this evidence is on that ticket.

## What was changed by this run

| what | sha or act | why |
|---|---|---|
| `job_result.py`, `selftest_job_result.py`, `job_result_boundary.md` | `39f136de9c8` | the two checker faults of part 1 |
| `control.py`, `selftest_route_down.py`, `route_down_boundary.md` | `b52219215a3` | the clone failure that marked a route down (part 2) |
| control store, `router.route_marks = true` | act `ct_000813`, 22:24 PST | the shipped switch was missing in the live store (part 2) |

Fresh read of each code fix: see the last lines of the closing message of the run.
