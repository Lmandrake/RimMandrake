# How the pipeline's components hand work to each other: the measurement

Item `RIMMANDRAKE_MEASURE_COMPONENT_INPUTS_OUTPUTS_BEFORE_ROUTING_EVERY_CASE`, step 1 of 3 (measure; then templates and
detectors; then one route for each case). This page designs nothing and changes no pipeline code.

- **Period:** 2026-11-22 00:00 PST to 2026-12-06 4:00 PM PST (fixed in the program, so a second run gives the same data).
- **Data:** `components.json` beside this page. Each count names the rule (a regular expression or a parser) that made it.
- **Program:** `python3 design/specs/2026-12-06-pipeline-integration/measure.py`. It reads the records and writes only
  `components.json`. Two runs on the same record gave the same bytes [measured].
- **Three answers stay apart.** A number is measured, and `0` means "looked and found none". `NOT LOOKED` means this
  run did not read that source, with the reason. `COULD NOT LOOK` means a source could not be read (no source gave this
  answer in this run). `NOT MEASURED` means no record ties the field to a later act.

## The answer in four lines

- In the period, 982 lines of the Conductor log asked for the Conductor (`NEEDS CONDUCTOR` or `DISPATCHER
  ESCALATION`). The rules class all 982 into a component and a kind. The `unclassified` group holds 0 lines. All 514
  lines that hold a form of "refuse" are classed too [measured].
- 389 lines report a failure or a refusal of a component other than the one that wrote the line. These are the
  hand-offs that failed [measured].
- Most asks come from five places: the incident ladder (261 lines), the launcher and its runs (150), the seat restart
  (130), `rimflow close` refusals reported by the outcome checker and the ticket lane (95), and Codex and Gemini job
  ends (88) [measured].
- Some of the asks need nothing. 39 of 50 "job ended: done" cases were already closed when the line was written. 28
  outcome-checker lines report an item that the checker itself closed. 5 "nothing to publish" refusals came after the
  item was closed [measured].

## Table 1: each component against its output kinds and their receivers

Lines of the Conductor log, by the program that wrote them [measured]. "To a program" means a program reads the
line next: the run end step reads each "run ended" line, and the left-open continuation relaunches. The run end step
then sends some lines on to the Conductor window: in its record (2026-12-05 on), it delivered 227 of 270 [measured].
"Alarm or note" includes the Conductor's own notes (189 lines) and its headless runs (51 lines). Those are its acts,
not outputs of the pipeline.

| component (the program that wrote the line) | lines | success | failure or refusal | alarm or note | to the Conductor | to the owner | to a program | to nobody | its most common failure or refusal (lines) |
|---|---|---|---|---|---|---|---|---|---|
| launcher (detached_helper.py) | 1712 | 1661 | 51 | 0 | 51 | 0 | 1661 | 0 | run ended: killed by a pipe stop (18) |
| run end step (run_end_class.py) | 1355 | 0 | 17 | 1338 | 17 | 0 | 1338 | 0 | clone kept, not returned (17) |
| Ops dispatcher tick (dispatcher.py) | 515 | 1 | 196 | 318 | 499 | 16 | 0 | 0 | seat restart held: background command running (116) |
| work bundle | 239 | 174 | 41 | 24 | 65 | 0 | 0 | 174 | bundle refused or stopped (40) |
| Conductor window | 189 | 0 | 0 | 189 | 189 | 0 | 0 | 0 | 0 seen |
| ticket lane (list_dispatch.py) | 172 | 0 | 169 | 3 | 172 | 0 | 0 | 0 | no outcome check and no route (60) |
| outcome checker (list_effect.py) | 93 | 28 | 65 | 0 | 93 | 0 | 0 | 0 | check holds, close refused: nothing to publish (already closed) (36) |
| left-open continuation | 89 | 84 | 5 | 0 | 5 | 0 | 77 | 7 | continue limit reached (5) |
| Gemini/Codex job runner (conductor jobs) | 88 | 54 | 12 | 22 | 88 | 0 | 0 | 0 | job ended: void (4) |
| Dispatch tick (maturation_dispatch.py) | 85 | 0 | 0 | 85 | 71 | 14 | 0 | 0 | 0 seen |
| Conductor role (headless runs) | 51 | 0 | 0 | 51 | 51 | 0 | 0 | 0 | 0 seen |
| outside-review lander | 49 | 0 | 49 | 0 | 49 | 0 | 0 | 0 | outside-review branch not landed (49) |
| Work Desktop door | 48 | 25 | 0 | 23 | 48 | 0 | 0 | 0 | 0 seen |
| publish watchdog | 23 | 5 | 16 | 2 | 7 | 0 | 0 | 16 | a check slot holder died (11) |
| ops_watch (ops_watch.py) | 19 | 0 | 0 | 19 | 19 | 0 | 0 | 0 | 0 seen |
| account plan (account_plan.py) | 17 | 0 | 0 | 17 | 0 | 1 | 0 | 16 | 0 seen |
| pager (pager.py) | 7 | 0 | 0 | 7 | 0 | 7 | 0 | 0 | 0 seen |
| over-measure (overmeasure.py) | 5 | 0 | 0 | 5 | 5 | 0 | 0 | 0 | 0 seen |
| hand-written ask (no program) | 4 | 0 | 0 | 4 | 4 | 0 | 0 | 0 | 0 seen |
| repairs-told (repairs_told) | 4 | 0 | 0 | 4 | 4 | 0 | 0 | 0 | 0 seen |
| red dispatch (red_dispatch.py) | 3 | 0 | 3 | 0 | 3 | 0 | 0 | 0 | fix attempt ended, red item still ready (3) |
| incident ladder (incident.py) | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 0 seen |

## Table 2: whose output failed, for the lines that reached the Conductor or the owner

One component often reports another component's failure. Example: the outcome checker writes the line, but the refusal
is `rimflow close`'s. The column "failure or refusal" counts the lines that report a failure or a refusal of that
component [measured].

| component whose output failed or asked | failure or refusal | other asks (alarm, note, a success told) |
|---|---|---|
| incident ladder (`incident.py`) | 0 | 261 (each one an incident that no reader acked in time) |
| launcher (`detached_helper.py`) and its runs | 118 | 32 |
| seat restart | 130 | 0 |
| `rimflow close` | 95 | 0 |
| Gemini/Codex job runner | 12 | 76 |
| work bundle | 46 | 25 |
| ticket lane (`list_dispatch.py`) | 60 | 3 |
| Dispatch tick (`maturation_dispatch.py`) | 0 | 58 (rescue proposals, his stops, ceilings, hunts) |
| outside-review lander | 49 | 0 |
| Work Desktop door | 0 | 48 (messages from the Work Desktop) |
| role launcher (`role_launch.py`) | 16 | 27 |
| outcome checker (`list_effect.py`) | 0 | 28 (a close that worked, still told) |
| scratch cleaner | 18 | 9 |
| timer watch | 21 | 0 |
| helper watch | 9 | 11 |
| ops_watch | 0 | 19 |
| run end step (clone kept) | 17 | 0 |
| login watch | 1 | 12 |
| `./publish` (ledger publish, watchdog) | 6 | 0 |
| others (left-open continuation 5, over-measure 5, shape run 4, hand-written asks 4, repairs-told 4, pager 7, account plan 1, publish watchdog 2, Conductor window 1) | 9 | 24 |

## The twenty output kinds that cost the most waiting or the most Conductor acts

A **case** is one item (or one incident) that a kind of line named; repeats of the line on the same item count once.
The **wait** of a case runs from its first line to the first ledger event that settles the item (a close, drop,
supersede, wait or block, or any act of a hand), or for an incident to its first ack or close. A case still open at the
end of the period counts its wait to the end, so a sum is a floor where cases are still open. A **hand act** is a
ledger event of seat CONDUCTOR or OWNER with no run unit, or an incident ack by a seat other than Operations. Waits and
case counts are measured. The hand-act count is an ESTIMATE: a timer that calls `rimflow` with no unit also reads as a
hand. Rows 1 to 13 are the largest summed waits; rows 14 to 18 add the most hand acts; rows 19 and 20 have the most
lines among the kinds whose wait no record can show.

| # | output kind | written by | whose output failed | lines | cases | told after it was settled | waiting, sum (median) | hand acts | still open |
|---|---|---|---|---|---|---|---|---|---|
| 1 | bundle refused or stopped | work bundle | work bundle | 40 | 39 | 0 | 5962 h (212.2 h) | 7 | 23 |
| 2 | clone kept, not returned | run end step (run_end_class.py) | run end step (run_end_class.py) | 17 | 13 | 0 | 2588 h (253.63 h) | 2 | 8 |
| 3 | run ended: killed by a pipe stop | launcher (detached_helper.py) | launcher (detached_helper.py) | 18 | 17 | 0 | 943 h (0.14 h) | 10 | 4 |
| 4 | shape run ended, still no check and no route | ticket lane (list_dispatch.py) | shape run | 4 | 4 | 0 | 727 h (218.67 h) | 1 | 3 |
| 5 | run ended: outcome unknown (no exit read) | launcher (detached_helper.py) | launcher (detached_helper.py) | 5 | 5 | 0 | 664 h (203.0 h) | 2 | 3 |
| 6 | check holds, close refused: nothing to publish (already closed) | outcome checker (list_effect.py) | rimflow close | 36 | 29 | 5 | 628 h (0.33 h) | 3 | 2 |
| 7 | run ended with no LEFT OPEN note, check fails | ticket lane (list_dispatch.py) | launcher (detached_helper.py) | 34 | 14 | 0 | 556 h (2.01 h) | 8 | 3 |
| 8 | job ended: done | Gemini/Codex job runner (conductor jobs) | Gemini/Codex job runner (conductor jobs) | 54 | 50 | 39 | 518 h (0.0 h) | 1 | 3 |
| 9 | check holds, close refused: owed criterion | outcome checker (list_effect.py) | rimflow close | 24 | 10 | 0 | 416 h (0.14 h) | 3 | 1 |
| 10 | work runs ended, check still fails | ticket lane (list_dispatch.py) | launcher (detached_helper.py) | 32 | 14 | 0 | 260 h (4.95 h) | 4 | 3 |
| 11 | no outcome check and no route | ticket lane (list_dispatch.py) | ticket lane (list_dispatch.py) | 60 | 21 | 0 | 253 h (5.06 h) | 7 | 2 |
| 12 | close-fix run ended, close still refused (guard) | ticket lane (list_dispatch.py) | rimflow close | 18 | 8 | 0 | 202 h (6.24 h) | 5 | 3 |
| 13 | run ended: killed, cause unknown, no result | launcher (detached_helper.py) | launcher (detached_helper.py) | 6 | 5 | 1 | 115 h (0.0 h) | 4 | 0 |
| 14 | a run long on one check | Dispatch tick (maturation_dispatch.py) | launcher (detached_helper.py) | 27 | 15 | 0 | 25 h (0.98 h) | 11 | 1 |
| 15 | incident unacked: disk.pool or seat dirt | Ops dispatcher tick (dispatcher.py) | incident ladder (incident.py) | 16 | 12 | 2 | 4 h (0.06 h) | 10 | 0 |
| 16 | incident unacked: maturation (other) | Ops dispatcher tick (dispatcher.py) | incident ladder (incident.py) | 12 | 10 | 1 | 3 h (0.03 h) | 9 | 0 |
| 17 | incident unacked: timers failed | Ops dispatcher tick (dispatcher.py) | incident ladder (incident.py) | 12 | 9 | 1 | 14 h (0.07 h) | 8 | 0 |
| 18 | outside-review branch not landed | outside-review lander | outside-review lander | 49 | 5 | 0 | 10 h (0.86 h) | 2 | 0 |
| 19 | seat restart held: background command running | Ops dispatcher tick (dispatcher.py) | seat restart | 116 | NOT MEASURED | NOT MEASURED | NOT MEASURED | NOT MEASURED | NOT MEASURED |
| 20 | rescue proposed | Dispatch tick (maturation_dispatch.py) | Dispatch tick (maturation_dispatch.py) | 39 | NOT MEASURED | NOT MEASURED | NOT MEASURED | NOT MEASURED | NOT MEASURED |

What the rows say, in plain words:

- **Tickets that a work bundle refused wait longest** (row 1). The bundle says "the fix is unknown" or "needs the full
  list", and the ticket then has no program to take it. 23 of 39 were still open at the end.
- **A run's clone that is kept, not returned, waits about ten days** at the median (row 2). Nobody is named to return
  it.
- **Runs that end badly** (rows 3, 5, 7, 13) go to the Conductor as a log line. The Conductor writes a note on the item
  quickly (median 0.1 h for a pipe-stop kill), but the item then waits.
- **`rimflow close` refuses a close that the outcome check allows** (rows 6, 9, 12): 95 lines over 41 items [measured]. Some
  refusals come after the item is already closed.
- **A ticket with no outcome check and no route** (rows 4, 11) goes to the Conductor 64 times. A shape run that does
  not add a check leaves it waiting for over 200 hours at the median.
- **Incidents are acked fast** (rows 15 to 17): the median time from the escalation line to the ack is under 0.1 h.
  The cost is the act itself: 124 acks by the Conductor's seat (BENCH) and 5 by OWNER in the period.
- **The seat restart and the rescue proposals** (rows 19, 20) write many lines that name no item, so their wait is not
  measured.

## Inputs: what each component was offered, valid and invalid

Where a component keeps a journal of what it was offered, the program counts each kind. "Held" means valid, but a gate
or a hold made it wait. The ticket lane and the outcome checker count once per ticket per tick (ticket-ticks), not once
per ticket [measured].

| component | valid | held | invalid | the largest invalid kinds | what the component did with them |
|---|---|---|---|---|---|
| ticket lane (ticket-ticks) | 54,565 | 169,839 | 2,359 | close refused 993; too heavy to adopt 805; needs a shape 402; launch failed 107 | close-fix run, then a NEEDS CONDUCTOR line; a shape run; retry, then a NEEDS CONDUCTOR line after three |
| outcome checker (ticket-ticks) | 89,298 | 6,969 | 1,748 | close refused 1,748 | one NEEDS CONDUCTOR line; no second close until the item or the check changes |
| Dispatch tick (mod-ticks) | 9,500 | 276,130 | 2,388 | blocked 747; stopped 745; steward spent 401; ceiling 230; fixer spent 100 | paused the mod; a rescue proposal or an incident follows for some kinds |
| launcher (run records) | 1,603 | 0 | 26 | launch refused by a control OFF 18; refused, mod not advancing 4; no result, run dead 3 | the run never started, and the record says why |
| `./publish` (from 2026-12-03 only) | 2,898 | 0 | 118 | pipeline check red 27; replay conflict 26; nothing to publish 19; whole-tree check red 14; stopped (SystemExit) 12 | refused to the calling run, with the repair named |
| SteveDesktop test lane (jobs) | 585 | 0 | 73 | refused 47; invalid 22; cancelled 4 | the job ends with no verdict ingested |

The other components keep no record of what they were offered, so their inputs are `NOT LOOKED`; their outputs above
are the measured side.

## Assumptions that the record shows broken

Each assumption is a rule over the log kinds; the count is the lines that show it broken [measured].

| component | assumption | lines that show it broken |
|---|---|---|
| incident ladder | its reader (Operations) acks an incident before the ack time | 260 |
| seat restart | no background command or helper runs at a restart | 118 |
| Gemini/Codex job runner | a program takes up a job's end | 75 |
| outcome checker | `rimflow close` accepts a close when the outcome check holds | 65 |
| ticket lane | every ticket has an outcome check or a route | 64 |
| outside-review lander | a program can land a reviewer's branch | 49 |
| ticket lane | a work run that does not finish leaves a LEFT OPEN note or a wait | 34 |
| role launcher | a role run ends within its budget and its day | 34 |
| ticket lane | a close-fix run can make `rimflow close` accept | 30 |
| timer watch | a failed timer unit has a safe automatic repair | 21 |
| login watch | the live login stays alive | 12 |
| publish watchdog | a check-slot holder releases its slot | 11 |
| Gemini/Codex job runner | a provider job needs no live game and no Claude fallback | 6 |
| launcher | a run ends with a result file | 6 |
| ticket lane | a work bundle takes each ticket that it is given | 6 |
| publish watchdog | origin/main is readable | 5 |
| left-open continuation | a left-open run finishes within the continue limit | 5 |
| ticket lane | a launch that it makes starts | 3 |

## Other records of the components [measured]

- **The machine's load** (a shared resource, one row in the data): it shows as 3 incident lines "machine load over
  line", 3,418 ticket-ticks held by the ticket lane for machine load, 12 mod-ticks held by the Dispatch tick
  (`load_wait`), and in the Ops tick's own journal 350 source syncs and 93 ledger publishes killed at the tick's time
  budget.
- **The Dispatch tick's hand acts** (`hand_acts.jsonl`): 78 acts by a hand (27 hand moves, 15 settings edits, 14 hand
  runs, 7 ceiling releases, 7 clears, 4 coverage releases, 2 tick gaps, 1 hand close, 1 with no kind), plus 10 time
  corrections. It wrote 39 rescue proposals, and 53 rescue outcomes were recorded. 60 runs were voided by a hand.
- **`judge_beside.py`** (sealed verdicts of four mods): 40 rows; 19 judge loops ended on a real stop, 18 refusals,
  3 passes.
- **The filing gate** (`filing_refusals/`): 467 rows of refused or resolved filings by runs.
- **The Codex and Gemini job runner**: 62 jobs (37 Gemini, 25 Codex): 58 ended done, 3 stalled, 1 with no `done.json`.
- **The SteveDesktop test lane**: 658 jobs finished; 47 refused, 22 invalid, 4 cancelled; 215 done with no verdict
  ingested.
- Each example in `components.json` is the line's first paragraph, word for word, cut at 600 characters.

## What the earlier designs already cover

- `design/specs/2026-11-23-one-failure-classifier/`: one function (`failure_class.py`) decides whether an outcome counts
  against a check, a trial or a retry. It covers how a counter reads a run's end. It does not say who receives the end.
- `design/specs/2026-11-19-incident-news-and-program-routes/`: an alarm whose reading only aged is not news, and five
  repeat alarms are answered by a program inside a band. That is the one place where a route table (`alarm_routes.json`)
  already sends an output to a program. Here, 261 incident escalations still reached the Conductor.
- `design/specs/2026-11-22-list-outcome-checks/`: the outcome checker closes an item when its check holds. Its
  close-refused path gives 65 lines here (rows 6 and 9 and three smaller kinds): the hand-off to `rimflow close` fails there.
- `design/specs/2026-12-01-work-router/`: one program gives each ready job a machine, a provider and an account. It
  routes work before a launch. It does not route a job's end: the 75 job-end lines here.
- `design/RimMandrake/pipeline_interventions_census_2026-11-15.md`: about 134 Conductor interventions in
  2026-11-13..15, as lessons with a build state for each. It counted acts by hand. This page counts outputs by rule.
- Also read: `src/RimMandrake/rimflow/conductor_measure.py` (its log parser is the one this program uses) and
  `design/specs/2026-12-04-conductor-review/summary_and_plan.md` (245 asking lines in one week; "routine machine events
  should leave your window").

## What was not measured, and why

- **`rimflow close` refusals as the tool prints them.** The tool keeps no record of a refusal. They are counted only
  where a program reported them (the outcome checker and the ticket lane). NOT LOOKED.
- **The inputs of most components** (the Ops dispatcher tick, the job runner, the lander, the door, the run end step,
  the account plan, the game lock, the dead-man check, the fresh reader, `report_cards.py`). They keep no journal of
  what they were offered, or this run did not find one. NOT LOOKED.
- **The wait of lines that name no item and no incident**: the seat restart (122 lines), rescue proposals (39), role
  runs (43), timers (21), login (13), helper watch (20), the door's hourly lines, the pager. NOT MEASURED: no record
  ties a later act to the line.
- **The publish log starts 2026-12-03 06:16 UTC** and the run end step's class record starts 2026-12-05 03:08 UTC.
  Their counts cover only those days [measured].
- **Hand acts** are an ESTIMATE (see above). An act that the Conductor did outside the ledger (a launch, a reply to the
  owner, a fix landed with no ledger event on the item) is not counted.
- **What the Conductor did in prose** (189 window notes, 51 headless run notes) is counted as acts, not read for content.
- **SteveDesktop and the Work Desktop** were read only through the records that reach Archmagi (the testq records, the
  door messages, the job folders). Their own logs: NOT LOOKED.
- Minor findings are on `polish.md` beside this page. No ticket was filed.
