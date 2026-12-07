# One decider: the work bundle, the machine, the model and the account for every start

Design Version 0.3.0 of the decider. Written by the Conductor from the design talk with the user of 2026-12-07
(ledger item `RIMMANDRAKE_DESIGN_WITH_THE_USER_THEN_COMMISSION_ONE_DECIDER`, which holds the user's words). Order of work
that the user set: the Conductor writes this page; Codex gives it a deep review; Gemini builds it in slices, each
with its test.

Version 0.3.0 (2026-12-07): the Conductor rewrote sections 3 to 9 in a thin form, on the user's order. The page
of version 0.2.0 took Codex's deep review whole; its first two slices built 4,936 lines that nothing called. The
thin form keeps what answers a failure that happened here (section 1 and
`design/specs/2026-12-01-work-router/tripped_us.md`). It drops the job generations, the grants, the receipts, the
fencing keys, the seven-state life cycle and the assignment probabilities. `codex_review.md`, beside this page,
keeps Codex's full text as fix recipes for a failure that we meet later.

Sections 12 to 16 still hold the text of version 0.2.0 and are not yet rewritten. Where they disagree with
sections 3 to 9, sections 3 to 9 are right. No slice is filed from section 15 until it is rewritten.

This page builds on `design/specs/2026-12-01-work-router/design.md` (the work router). The router's claim store,
route journal and allowance reading stay. Section 15 lists the parts of that design that this page replaces.

## 1. What is wrong today

Measured on 2026-12-07:

- Five programs and one person place work, each by its own rule: the Workshop ticket lane (`list_dispatch.py`), the
  Codex and Gemini lane (`codex_lane.py`, `gemini_lane.py`), the mod tick (`maturation_dispatch.py`), the Work Desktop
  worker that picks its own tickets (`gemini_worker.py`), the whole-job router (`work_router.py send`), and the
  Conductor by hand (`detached_helper.py launch`).
- The router's plan runs in shadow and kept no record of its plans until today.
- The router's provider rule is an allow-list (Codex: a ticket with a failing test; Gemini: reads; Claude: the
  rest). The standing ruling of 2026-12-07 says the opposite: any provider can do any pipeline job.
- A stuck Claude run climbs a ladder (`left_open_continue.ladder_step`). A stuck Codex or Gemini run has no
  ladder: "no step is guessed" for a model of no tier.
- The account plan decides switches with no reading of the work that waits.
- 110 Gemini jobs were voided one at a time over several days because the `agy` program was not found. No program
  marked the route as down and no alarm rang.
- Seven Gemini jobs were cut by a 3,600 s limit that belonged to a git call.
- Three launchers write three shapes of run record. The sign-of-life read and the filing judge read only Claude
  transcripts (the filing judge was repaired for Codex today).

## 2. What the user ruled (2026-12-07)

1. One decider binds every start: tickets, mod stage roles, judges and the Conductor's hand launches. It is
   switched on for all of them at once, with no lane-by-lane roll-out.
2. Any provider can do any job. A reservation of a job for one model or harness needs evidence, and is recorded in
   the guard that enforces it. Reservations with the user's word: only Codex makes graphics; a job that must listen
   to audio goes to Gemini. The art judge is a candidate, to be shown by measurement.
3. The key that decides how low a job may go is how checkable its result is, with the reach of an uncaught error
   beside it. The job kind is a tag for learning. It does not route.
4. A forward predictor of success is wanted and may fail for lack of data. It advises only.
5. A provider with no history on a kind of job gets real work at once.
6. The program records results. The Conductor reads the ensemble in a daily review and decides whether to switch
   something off. Occasional failures are not a reason; repeated failure patterns are. The record must be good
   enough to update the fleet ladder (`~/dev/Lodestar/claude/rules/subagents.md`).
7. A change of the account plan for waiting work is a Conductor decision.
8. Effort is a policy: each model starts at a stated effort and has stated conditions to raise the effort or the
   model. Escalation is part of this design.
9. No paired trials now. They go on a standing list of useful work for allowance that is about to expire. Someone
   is alerted to run that list.
10. The roles that have no provider setting get one. The one launch door is folded into this build, on top of
    what the fleet page and Augur already read.
11. Hooks for Codex and Gemini runs: a `Stop` hook holds a job at its end while a filing refusal is open, on all
    three harnesses, now. A guard before a tool call is added one guard at a time, only when a harm is seen.
    Section 11 holds the design and the measurements.
12. No known failure is routed to the Conductor when the right act is also known.

## 3. The words and who owns what

- **Job**: one piece of work that a pipeline says is ready: a ticket, a stage step of a mod, a judge's look, or a
  hand launch of the Conductor. A job keeps the id that it already has (the ledger item id, or the mod and its
  stage). The decider makes no second identity for it.
- **Start**: one launch of a run for a job. Its id is the name of its systemd unit.
- **Route**: a machine, a harness (Claude Code, Codex or `agy`), a model, an effort and an account.
- **Claim**: the router's present claim: one owner for a job. The claim is held until the end of the run is known.
- **Route down**: a mark on one route, with its cause and the probe that reopens it.
- **Unknown**: a run that started and whose end nobody can read.

A job is in one of five states: waiting, claimed, running, ended, unknown. Each waiting job shows its reason and
the event that ends the wait.

Who owns what:

- The pipelines say what is ready, what passed and what is closed.
- The decider chooses the route of each start. When a start fails for a reason of the system, the decider gets the
  job started again.
- The account plan (`./acct`) owns the lines, the switches and the stop of a live run.
- The control store (`./pipe`) owns the holds and the stops.

The decider gets no new authority over the game, a publication, an account or a review.

Four promises of the present router stay, each with its present test carried over:

- One job has one live start.
- A claim is released only when the end of its run is known.
- The machine that starts a job reads the holds and stops again at that moment.
- A machine that cannot read the control store starts nothing.

## 4. How low a job may start

### 4.1 Two fields on the job

The floor of a job comes from two fields: its **level** (how well a program can check the result) and its
**reach** (how far an uncaught error goes). The person or run that files the job writes them. When they are
absent, the decider reads them from the job by the rules below. The decider never holds a job back because a
field is absent.

### 4.2 Level

| Level | What checks the result |
|---|---|
| 1 | A test that was seen red before the work |
| 2 | A build, a validator or a regression test that passes |
| 3 | A calibrated judge with its reference |
| 4 | A reader with a rubric and no calibration |
| 5 | A person, or the game in play |

- A job with no check goes at level 2. Its run writes the check first (`rimflow shape`) and then does the work, as
  the Workshop Pipeline does today.
- A check that cannot run (a missing fixture, a service that is down) reads "could not look". It is a fault of
  the system and is repaired. It is not a red test and it is not level 5.
- A builder does not pass by the removal or the weakening of its own check. A change to a deciding check follows
  the present rule (`maturation.py red-seen`, shown red on a planted fault).

### 4.3 Reach

| Reach | Meaning | Read from the job when absent |
|---|---|---|
| clone | The work stays in a job clone until a landing door takes it | `needs offline`, and no pipeline file |
| main | The work changes a gate, a judge, a limit or other pipeline machinery | a path that `pipeline_files` matches |
| outside | The work changes a game, an account, a machine or an installed file | `needs bridge`, `deploy` or `game-up` |

A run that only reads an account or a game has the reach clone.

### 4.4 The floor table

The table is a first guess. The results of section 8 correct it.

| Level | clone | main | outside |
|---|---|---|---|
| 1 or 2 | rung 1 | rung 1 | rung 2 |
| 3 | rung 1 | rung 2 | rung 2 |
| 4 | rung 2 | rung 2 | rung 3 |
| 5 | rung 2 | rung 3 | rung 3 |

- Rung 1 holds Sonnet, the default Gemini model of `agy` and the Codex model at its default effort. Rung 2 holds
  Opus and the top Gemini and Codex models at high effort. Rung 3 holds Fable 5.2.
- `effort.py` holds the one list of models, their efforts and their rungs. The control store holds the floor
  table with its date. No other file states either.
- The present doors keep their own refusals: the fresh reader of a code fix, `art install`, the game lock and
  `./acct`. The floor adds nothing to them and removes nothing.
- A reserved job (art, which only Codex makes; a job that listens to audio, which only Gemini does) takes the top
  model of its provider when that provider has no model on the rung of the floor.
- A bundle takes the highest floor of its members. Jobs with different reservations are not put in one bundle.
- A blind boundary stays: the judge or reader is a run that did not make the work, on any provider.

## 5. Job kinds and work routes

A kind is a tag for learning. A kind does not decide a provider.

- Building: a code fix with a failing test; a new code build; a mod content build; art.
- Thinking: system design; game design text; system debugging at pipeline level; data analysis and interpretation.
- Judging: a fresh code read; a gate verdict; a look at a picture; a listen to audio.
- Driving: a live game.

An unknown kind is recorded as unknown and stops nothing. A run that finds its work is larger than its work
route (Tweak, fast add, ticket, full pipeline) changes the route on the same job. It files no new ticket for the
change.

## 6. The joints

Each joint names what passes across it. Each table row is a failure that happened here, with its act. A failure
that never happened here has no row. `codex_review.md` holds the recipes for those.

### 6.1 A pipeline asks for a start

The lane gives the decider the job id, its step, its priority, its level and reach, its needs (offline, bridge,
game), its mod, its pins (a machine, a game, a session) and its provider order, if it has one.

| Case | Act |
|---|---|
| The outcome check of the job already holds | Close the job. Start no builder |
| The job has a hold, a block or a `pipe off` | Show the wait with its reason |
| The job waits on a ticket that is finished | Ask the pipeline to clear that block |
| The provider order names no known provider | Print the valid names. The filer corrects the order. Never pick another provider |
| The ordered provider is down | The job waits for that provider. Show the cause |

### 6.2 The decider chooses and starts

1. List the routes that are open for the job: its reservation, its floor, its pins, the load line of the machine
   and the gate of the account.
2. Put first the route whose allowance expires soonest (Burn Mode, then the nearest reset). After that, use the
   configured order. Do not compare the percent left of two different accounts.
3. A provider with no history on this kind of job is on the list like any other.
4. Write the claim and one line in the route journal. Then launch.
5. A job with no open route waits. The decider goes on to the next job.

At the launch, the machine reads again the holds, the outcome check and the account gate. After a restart of the
decider, a claim with no launch is launched again.

| Case | Act |
|---|---|
| The program of the harness is absent | Mark the route down at the first failure. Ring one alarm. Jobs with no provider order go to another route; ordered jobs wait |
| The sign-in of an account is absent | Mark the routes of that account down |
| The load line or the account gate is closed | No start. The job goes back to waiting |
| The model name is unknown | Print the valid names. Skip that route until `effort.py` is corrected |
| The same refusal comes twice | Do not send the same input a third time. The refusal names its repair |

### 6.3 The run record and the sign of life

One record shape for the three harnesses, written before the launch: the job id, the unit, the machine, the
harness, the model, the effort, the account, the clone, the brief, the start time, the session id (when the
harness gives one), the path of the transcript or the Augur record, the state, and the last sign of life with its
source.

Each harness has three acts: start, look up by unit, stop.

- The sign of life of a Codex or `agy` run comes from Augur. Where Augur has no record, it comes from the process
  of the unit.
- A run that gives no sign is **unknown**. Its claim stays and one alarm rings. Silence alone never kills a run
  and never starts a second one.
- A job has no limit on its whole run time. A limit on one command keeps its named danger.

### 6.4 The end of a run

One end record: the job id, the unit, the result (a commit, or a clone that holds the work), the reading of the
outcome check (pass, fail, could not look), the filing refusals with no answer, the usage and the class of the
cause.

| Case | Act |
|---|---|
| The work landed and the check holds | Close the job |
| The work is in a clone | Put it on the list that the lander reads. The claim stays until it lands |
| The check fails | Section 7 |
| The run set the work down (`LEFT OPEN`) | The job goes back to waiting with its note, its owner and its next step |
| The system killed the run | Void it. The spend stays counted. Start again after the repair of the cause |
| No end record | The run is unknown |
| Main moved | `./publish` rebases, as today |

### 6.5 The accounts

The decider reads the account plan: what is left, the line, the reset, the age of the reading, Burn Mode and the
live sign-in. Two machines on one account are one total.

- A stale reading asks for a new one, also when no job is ready.
- At the line, no new start. The account plan handles the live runs.
- Work that waits for a change of a line or of a sign-in goes on the demand line. The Conductor decides.

### 6.6 The control store

The decider reads the holds, the stops, the reservations, the floor table and the route-down marks. A
reservation names its job, its provider, its evidence and its date. A refusal prints the reservation.

### 6.7 Alarms and the Conductor

- A route that is down rings one alarm for the route, not one for each job.
- An unknown run rings one alarm.
- One daily count reads the jobs with no owner and the jobs with two owners (built on `no_home.py`). It changes
  nothing.
- The Conductor gets only these: a change of the account plan, a review decision, a job that tried every step of
  section 7, and a failure with no known act.

## 7. Effort and escalation

Each model starts at the effort that `effort.py` names.

A job climbs one step when a run ended and one of these is true: the outcome check failed; a filing refusal
about the work itself has no answer; a significant finding of a reader is still there after its repair.

These are not reasons to climb: a red test during the work, a fault of the system, a wrong check.

The steps, in order:

1. A higher effort on the same model.
2. Another provider on the same rung, as a fresh run.
3. A model on the next rung, as a fresh run.

The job keeps the list of the routes that it tried. No route is tried twice. When no step is left, the Conductor
gets one handoff with the list. A blind judge does not climb: a refusal by the judge is about the maker's work.

## 8. Records and the daily review

Each start writes one line in the route journal: the job, its kind, level and reach, the route and why it was
chosen, the start and the end, the outcome, the cause, the usage (UNMEASURED when unknown) and its step of
section 7. A job that three providers tried has three lines.

The daily card of the Conductor shows counts by kind, level and provider: started, landed at the first start,
landed after a climb, failed, killed by the system, still waiting, and routes that were down.

- A cell with fewer than 20 ended jobs shows counts and no rate.
- Where two providers got different work, the card says that the better provider is unknown.
- A Conductor decision (a reservation, a rung, a size of bundle) goes in the control store with its evidence and
  date. A change of the fleet ladder file quotes that evidence.
- Paired trials stay on the list of section 10.

## 9. The demand line

Each pass of the decider prints the waiting jobs: the reason, the age and the event that ends the wait. The pass
also prints, for each account, the allowance that expires unused at the present rate. The account plan reads the
demand line and changes nothing by itself.

## 10. Useful work for allowance that is about to expire

A standing list, one file in the control store's care, each entry a generator of small jobs. An entry must be
safe to drop midway, land value in small units, and make no review pile for the user.

Entries at the start: blind reads of flagged or unread code; art redraws of borderline cases (Codex allowance
only); paired trials on a recent level 1 or 2 job where a cell is thin; stale design documents read for
contradictions; old tickets read for stale, irrelevant or harmful ideas; system logs read for performance and
tuning work; the first read of waiting tickets, with their missing acceptance tests written; calibration of each
judge on another provider's model; planted faults in our own checks; boundary pages for code on a mod's next-step
path; past transcripts read for unfiled lessons and unhomed words of the user; rules checked against code.

When Burn Mode reads on, the decider may instantiate deduplicated jobs from this
list after higher-priority ready work that can use the same resources. Every
generated job uses the normal offer, claim, placement and result contracts.
Generators have stable keys and configured queue bounds; repeated passes do not
create duplicate work.

A reserve-work incident opens when measured allowance remains at risk and no useful
reserve work is admitted despite eligible entries and usable capacity. It reports
the actual blocker and closes when work progresses or the risk ends. Alarm
deduplication is per pool/window/incident, so a later reset can produce a new alarm.

A fall in the account meter alone does not prove this work progressed: interactive
or other-project use may consume the same pool. The Conductor maintains the list.


## 11. Hooks for Codex and Gemini runs

The measurements are in `~/dev/Dispatch/docs/research/2026-12-07-hooks-across-harnesses/FINDINGS.md` (Dispatch
commit 7155d9e; 124 headless runs on Claude Code 2.1.332, Codex CLI 0.174.0 and `agy` 1.5.25). On every harness
a JSON deny from a `PreToolUse` hook blocked the call 3 of 3 times, and a `Stop` hook that refused the end held
the run 3 of 3 times, also with the skip-permissions flag on.

### 11.1 The `Stop` hold (built now)

- One hook script holds a job at its end while the job has a filing refusal that is not answered. The script
  reads the same list of unanswered refusals that the end record of 6.4 carries. It answers with the reason and
  the repair, so the run does the repair and ends again.
- One adapter for each harness stands in front of that script and speaks the harness's own form: Claude Code as
  today; Codex `{"decision":"block","reason":...}`; `agy` `{"decision":"continue","reason":...}`. The adapter
  answers in JSON on stdout. It never answers by exit code alone, because `agy` ignores exit code 2.
- The hold has a count of 3 blocks for one end, after which the run ends and the end record carries the refusals
  as unanswered. Danger guarded: a model that answers DONE again without the repair (Codex did so in 2 of 6
  measured holds) would loop without end.
- Codex runs no hook that it has not trusted, and skips it without a word. The launcher installs the hook at
  repo level and starts the job with the project trusted (`codex exec --trust`).
- `claude --bare` skips hooks. No job launch uses it.

The hold does not change the record schema of section 6. Under every option an unanswered required filing
refusal blocks a successful handoff in the end step (6.4). The hold adds that the run itself repairs the refusal
before it ends. A violation that must be prevented before a mutation needs a guard at that mutation door (11.3);
an end record cannot prevent it.

### 11.2 The canary (built with the hold)

All three harnesses fail open: a hook that crashes, prints bad JSON or runs past its timeout lets the act pass
with no word to the model. So each job start plants one violation and must see it refused. A job whose canary is
not refused does not start, the route is marked down (5), and the one alarm rings.

### 11.3 A guard before a tool call (one guard at a time, on a seen harm)

No shared-tree harm from a Codex or Gemini job is on record: they work in clones of their own. A guard is added
when a harm is seen, with the harm written beside it (`CLAUDE.md` §No limit without the danger it guards). Each
such guard respects these measured traps:
- Codex's `PreToolUse` does not see input sent into a running shell (escaped 3 of 3). A Codex guard refuses the
  opening of an interactive shell, not only the commands.
- The `agy` payload carries the whole user prompt. A guard matches on `toolCall.args`, never on the raw payload.
- A guard answers in JSON on every harness.

### 11.4 Not measured

Dispatch has since shown that the subagents of all three harnesses obey hooks (the user's word, 2026-12-07; the
record is Dispatch's). Still not measured: MCP and web tools; whether Augur's tap on the same event still
records a session when a second hook is installed (slice 14 of section 15 reads that tap, so slice 33 tests it first).

## 12. Roles and judges on any provider

Roles have a routing policy in the control store: open by default, with explicit
orders or evidenced reservations where required. A provider setting is not an
implicit permanent reservation.

Each role declares its required tool capabilities and permitted effects. Harness
adapters implement and test those capabilities. A missing capability excludes that
candidate with evidence; lack of provider history alone does not.

Judge calibration is keyed by family, rubric/prompt revision, reference-set version,
exact model version, effort and relevant harness/tool configuration. It records the
applicable task scope, score, date and expiry/invalidation rule.

A judge may run only where that calibration applies. The same planted cases are
used across configurations. Failure records its measured scope; it does not
automatically reserve unrelated work.

Calibration jobs for Gemini and Codex remain on the expiring-allowance list and
may be commissioned directly. The art judge remains on its current applicable
configuration until another configuration passes calibration.

## 13. Switch-on: every lane together

`decider.binds` changes all managed lanes together. There is no lane rollout.

Before activation:
- inventory every automatic, manual, resume, lander, judge and live-role start door;
- verify that each door validates an authentic current grant for the exact attempt;
- enforce one apply writer and migrate/reconcile all live claims and pending sends;
- pass section 15's dependency and recovery tests;
- complete real launch/return canaries for every enabled provider/machine route;
- compare a captured day's plans and placements, with missing evidence marked;
- demonstrate the independent reconciliation view and rollback authority transfer.

A disagreement with old placement is classified as a defect, an intended correction,
or unknown. Correct new waits are permitted. Missing historical facts do not count
as a replay pass.

Activation uses one control revision and a global handoff barrier. Existing runs
retain reconciled ownership and receipt handling. No old starter may place work
outside the new authority.

Each enabled route receives a daily non-destructive connection canary. Program,
sign-in, transport and work-check failures are classified separately. A failed
work check alone does not prove the provider program is unavailable.

The day-after acceptance reading is a fresh independent reconciliation with:
- complete coverage of pipeline-ready work and observed managed starts;
- zero unexplained or multiply owned obligations;
- zero starts without current authorization;
- end-to-end progress for available active lanes, with genuine waits explained.

The displayed acceptance value is the count of unexplained lifecycle exceptions.
It is valid only while coverage and freshness are complete.

Rollback stops new grants globally, reconciles or retains all active claims,
transfers compatible ownership to the old lanes, then releases their start barrier.
Changing the setting alone never frees claims or establishes that remote work ended.

## 14. Offline simulation and replay

The real decision and lifecycle code runs against a fake clock, machines, meters,
launchers and mailbox transport. Planning/shadow mode performs no claim, probe,
send, landing or account mutation.

Tests cover each section-6 error route and crashes before and after every durable
handoff. They include lost acknowledgements, duplicate and conflicting receipts,
writer replacement, bundle races, control changes, resets, account stops,
disconnects, delayed results and rollback.

Use the supplied `tripped_us.md` scenarios as the regression inventory. Each
scenario is linked to an executable case or explicitly marked not yet covered.

Replay consumes facts and revisions in observation order. Store source time and
arrival time separately and compare UTC instants. Mark missing arrivals, meter
facts and execution evidence. Counterfactual runtime, burn and outcome assumptions
remain explicit.

Replay proves decision and recovery invariants. Real canaries prove installed
programs, sign-in, adapters, transport and return paths. Neither establishes
comparative provider quality.

## 15. Build slices

This list is of version 0.2.0. Do not file a slice from it (see the note at the top of the page).

Each slice is a separate job with an acceptance test observed failing before the
implementation. A fixture test must assert a wrong effect is prevented or a required
effect occurs; merely accepting a fixture's record shape is insufficient.

1. **Versioned identities and contracts.**
   Test: reject an offer/result with a mismatched generation, check revision or
   required field; accept an explicit unknown optional reading without inventing it.

2. **Claim/outbox transaction and writer ownership.**
   Test: crash after claim commit but before send; restart preserves one owner and
   one pending attempt. A replaced writer cannot issue a grant.

3. **Idempotent supervisor pickup and cancellation.**
   Test: race duplicate delivery against cancellation; exactly one disposition
   wins, and no key starts twice.

4. **Authoritative pickup and control ordering.**
   Test: a hold committed before grant consumption prevents execution; a later stop
   preserves its requested disposition. An unreachable authority grants nothing.

5. **Acceptance-check runner and evidence classification.**
   Test: distinguish expected assertion failure, green result, invocation failure
   and unavailable environment. A missing fixture cannot establish level 1.

6. **First-read bootstrap and offer validation.**
   Test: missing acceptance metadata creates one first-read obligation without
   dropping or recursively duplicating the original job.

7. **Model/effort catalog and floor enforcement.**
   Test: no below-floor configuration is selected; an unsupported effort cannot be
   silently substituted; a gate change requires the independent reader.

8. **Account admission and refresh.**
   Test: two machines share one pool total; reset invalidates an old sample; stale
   meters refresh without ready work; closed admission does not erase live spend.

9. **Reservations and runtime refusal.**
   Test: graphics/audio constraints hold across harness/model identities; a pin
   never falls back; an undocumented guard refusal creates a repair obligation.
   Add the narrowly scoped lint after runtime enforcement exists.

10. **Candidate enumeration and ranking.**
    Test: an eligible new provider receives work with no history; a blocked
    high-priority offer does not prevent a lower ready offer using another route;
    unrelated pool percentages are not treated as comparable capacity.

11. **Compatible bundle construction.**
    Test: mixed incompatible reservations split; held/dependent members are not
    sent; every remainder stays offered; partial success closes no failed member.

12. **Shared durable run-record writer.**
    Test: kill launch preparation before execution; the attempt remains discoverable
    by key without a provider session ID.

13. **Claude launch adapter.**
    Test: real adapter contract against a controllable harness stub covers duplicate
    start, lookup, cancellation, exit and receipt replay.

14. **Codex launch adapter and session join.**
    Test: the same contract plus missing/delayed Augur join uses the supervised
    fallback without declaring the healthy process dead.

15. **Gemini mailbox grant/receipt transport.**
    Test: disconnect, duplicate mail and lost acknowledgement retain one grant and
    one owner; a heartbeat gap cannot authorize replacement.

16. **`agy` launch adapter and fallback progress.**
    Test: missing binary produces no execution; no conversation ID still yields
    supervised progress and a replayable terminal receipt.

17. **Route incidents, probes and recovery.**
    Test: 110 unpinned missing-program offers produce one open route incident and
    no repeated failed starts; pinned offers wait; recovery reopens admission.

18. **Liveness and unresolved-execution recovery.**
    Test: collector lag does not kill healthy work; confirmed death recovers;
    uncertain remote execution retains its claim and opens a recovery incident.

19. **Verified results and landing fences.**
    Test: after replacement, an old result arriving first cannot land; duplicate
    receipts apply once; mismatched artifact/provenance is refused.

20. **Durable landing and closure transfer.**
    Test: crash after result acceptance but before lander pickup leaves discoverable
    work; main movement rechecks need and outcome before publication.

21. **Set-down and check-repair transfer.**
    Test: parent release cannot precede durable successor acceptance; replay does
    not file twice; deleting an acceptance check cannot establish success.

22. **Finite escalation cursor.**
    Test: duplicate triggers advance once; provider alternation cannot cycle;
    impossible reserved-provider successors terminate as exhausted; system faults
    repair or wait without raising effort.

23. **Judge calibration contract.**
    Test: changing effort, prompt or reference version invalidates an inapplicable
    calibration; a valid rejecting verdict fails the maker, not the judge process.

24. **Ticket-lane offer and start adapters.**
    Test: Workshop, Codex and Gemini ticket callers submit current offers and cannot
    bypass claims through their old autonomous pickup paths.

25. **Mod-stage and live-role adapters.**
    Test: preserve stage readiness, game/session pins, pauses and bridge authority;
    an eligible provider without history is not refused for that reason.

26. **Judge and manual start adapters.**
    Test: judge, examiner and hand-launch doors require placement; a manual pin is
    retained; resumed starts re-enter current gates.

27. **Assignment and attempt event records.**
    Test: two failed providers followed by a successful third retain three correctly
    attributed attempts, costs and assignment contexts; pending jobs remain visible.

28. **Daily review and demand projections.**
    Test: thin cells show counts without rates; noncomparable assignments cannot
    produce a provider ranking; each wait retains its owner and recovery event.

29. **Expiring-allowance generation.**
    Test: repeated passes create no duplicate reserve jobs; ordinary eligible work
    keeps priority; unrelated account consumption cannot masquerade as reserve
    completion; a new pool window can open a new incident.

30. **Independent lifecycle reconciliation.**
    Test: inject an unoffered ready job, an unauthorized machine start, an orphaned
    handoff and a duplicate owner; each increments the exception count.

31. **Global bind, migration and rollback barrier.**
    Test: all inventoried doors refuse missing or replayed grants; rollback with a
    disconnected live attempt retains its claim and cannot duplicate the start.

32. **Recorded replay and live connection acceptance.**
    Test: replay has zero live side effects and identifies missing evidence.
    Execute and verify each enabled route's canary, including failure recovery.
    Activation requires the global section-13 acceptance conditions.

Delete the superseded router provider allow-list, provider preference, fixed Gemini
host rule and old build order when the replacements are complete. Keep the prior
claim, uncertainty, account, pipeline-authority and rollback guarantees unless this
page explicitly strengthens them.

33. **The `Stop` hold, its three adapters and the start canary (section 11).**
    Test: for each harness's answer form, a job with an unanswered refusal is held and one with none ends; the
    hold lets the run end after 3 blocks with the refusals on its end record; a hook that crashes fails the
    canary and the job does not start; the Augur tap still writes its session record with the hold installed.

**How the slices are filed.** The Conductor reads each slice against `CLAUDE.md` §Touching code has a cost when it
files the slice. A slice that guards a failure that happened (the 110 voided Gemini jobs, the 3,600 s cut, a
duplicate start in `tripped_us.md`) or one with a concrete case in normal use is built before the switch-on. A
slice whose failure has no concrete case yet is filed as hardening, to be built when that failure is seen. The
switch-on conditions of section 13 are read against the slices that were built.

What this page replaces in `design/specs/2026-12-01-work-router/design.md`, to be deleted there when slices 10 and
11 land: §Work each provider can take (the allow-list); the provider rule in §One decision for each work step
("prefer Codex on jobs in its current lane"); "A Gemini run uses the Work Desktop"; §Build order for Codex. The
scope limit "it does not take game, bridge, stage or review authority from the pipelines" stays.

## 16. Unknowns and the evidence that resolves them

- Exact supported model IDs, efforts and initial rung assignments: catalog
  capability probes plus dated policy; performance remains an initial guess.
- `agy` usage and conversation identity: observed adapter canary and captured
  receipts. Unsupported values stay UNMEASURED or unknown.
- Codex/Augur job join: an observed start-to-session-to-result trace; otherwise use
  the durable attempt identity and supervised fallback.
- Judge transferability: applicable calibration for each exact configuration.
- Hook behaviour: measured and ruled (section 11). MCP tools, web tools and the Augur tap beside a second hook
  are not measured. No required pre-mutation protection may depend on an untested hook.
- Non-Claude live-game roles: measured tool capability and preserved game/session
  authority, followed by a real eligible job. No provider-history prerequisite.
- Existing claim, launcher, stop and escalation guarantees: inspect the relevant
  implementations and link each claimed guarantee to its acceptance test.

An unresolved fact either has an explicit safe fallback or blocks only the
capability that depends on it. It never silently becomes proof of room, successful
verification, stopped execution or completed work.
