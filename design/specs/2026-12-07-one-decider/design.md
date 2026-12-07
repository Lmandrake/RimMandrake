# One decider: the work bundle, the machine, the model and the account for every start

Design Version 0.1.0 of the decider. Written by the Conductor from the design talk with the user of 2026-12-07
(ledger item `RIMMANDRAKE_DESIGN_WITH_THE_USER_THEN_COMMISSION_ONE_DECIDER`, which holds the user's words). Order of work
that the user set: the Conductor writes this page; Codex gives it a deep review; Gemini builds it in slices, each
with its test.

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

## 3. The words

- **Start**: one launch of one agent run on one machine.
- **Job**: the unit that the decider places: one ticket, one Work Bundle, one stage role of one mod, one judge
  call, or one hand launch.
- **Offer**: what a pipeline hands the decider for a ready job (section 6.1).
- **Placement**: the decider's answer: bundle members, machine, provider, model, effort, account (section 6.2).
- **Provider**: Claude Code, Codex (GPT) or `agy` (Gemini; `agy` also carries Claude and GPT models on its own
  pools).
- **Rung**: a level of the fleet ladder. A rung holds models of several providers.
- **Route down**: a provider on a machine that the decider has marked as not usable, with the cause and the
  reading that will open it again.

## 4. The two fields that set the floor

### 4.1 Checkability: how strong the success signal is

The level is read from the check that the job carries. No agent judges it.

| Level | The signal | How the level is read | Example |
|---|---|---|---|
| 1 | A test that is red before the work and green after it, with the intended behaviour stated | The offer names an acceptance test, and the test reads red now (`rimflow shape`, `--effect`, a must-fail launch check) | A defined bug with its acceptance test |
| 2 | A machine check that the result must pass and that does not prove the intent | The offer names checks that read green now and must stay green, or a validator, a build or a schema | A def edit that must still parse and load |
| 3 | A CALIBRATED judge compares the result with a reference | The offer names a judge family that reads CALIBRATED for the model that will judge | A sprite against canon; a scene against a bar |
| 4 | An uncalibrated reader reasons about the result | The offer names a reader and no calibration | A system design read against the rules |
| 5 | Only a person or the world can tell | The offer names the user, or `Acceptance test: none, <reason>` with no reader | A game design the user will like; an unknown spectrum |

An offer with no readable check is level 5 until its first read gives it one. The first read of a ticket
(`rimflow shape`, `roles/list_shape.md`) already records the ticket's checks; it now also records the level.

### 4.2 Reach: what an uncaught error can touch

| Reach | Meaning | Read from |
|---|---|---|
| clone | The work stays in the job's own clone until a gate passes it | Offline work that lands through `./publish` or `./tweak` |
| main | The work changes what other runs read at once, or changes a gate, a judge or a limit | Paths under `pipeline_files`; a control-store write; a calibration row |
| outside | The work acts on a thing outside git: a game, an account, a machine, art that the user kept, a message | The offer's required tools: a game claim, `./acct`, a deploy, `art install`, a pager |

### 4.3 The floor table

The floor is the lowest rung that may take the job. The table lives in the control store, with its date and its
evidence. The first table is a guess and says so.

| Level | Reach clone | Reach main | Reach outside |
|---|---|---|---|
| 1 | rung 1 | rung 1 | rung 1 |
| 2 | rung 1 | rung 1, with the fresh reader | rung 2 |
| 3 | rung 1 | rung 2 | rung 2 |
| 4 | rung 2 | rung 2 | rung 3 |
| 5 | rung 2 | rung 3 | rung 3 |

Rungs at the start (a guess; the results record corrects it; the ruling stays in the fleet ladder file):
rung 1 holds Sonnet, the Gemini model that `agy` runs by default and the Codex model at its default effort; rung 2
holds Opus and the top Gemini and Codex models at high effort; rung 3 holds Fable 5.2. `effort.py` gains one table
of the three providers' models by rung; no other file restates it.

A blind boundary is not a rung: a judge, a fresh reader or an examiner is a run that did not make the work. A
different provider than the maker's satisfies it at least as well as a different session of the same provider.

## 5. The job kinds (a tag, not a route)

Building: code fix with a failing test; new code build; mod content build; art making.
Thinking: system design; game design text; system debugging at pipeline level; data analysis and interpretation.
Judging: fresh read of one code fix; gate verdict on written evidence; visual look at pictures or a scene; listen
to audio.
Driving: live game driving.

The filer may name the kind. The first read confirms it. An offer with no kind carries `kind: unknown`; the job
still runs, and the daily review counts the unknowns.

**The route of a small change.** The first read also records the route: Tweak, fast add, ticket or full pipeline.
The route follows from what the change is (no new bar and only offline checks: a Tweak). The filer may suggest a
route. `./tweak` and `fast_add.py` keep their own refusals at the landing. A run that finds the work larger than
its route changes the route on the ticket and goes on; it files no new ticket.

## 6. The joints

Each joint lists what crosses it, the assumptions that a test must hold, and each error with its route. A route to
the Conductor appears only where the right act is not known.

### 6.1 Pipeline to decider: the offer

Crosses: project, item or bundle id, step, item revision, kind, checkability level with the check that gives it,
reach, required tools (game, session, bridge, a named machine), files or mod, independence rule (the runs that made
the work), priority, ready time, route, a provider order if the user or the Conductor gave one.

| Assumption to test | Error | Route |
|---|---|---|
| The item exists on origin/main at the offer's revision | The filing is local only | Refuse the offer with "publish and offer again"; no claim is taken (today's `an_unpublished_filing_cannot_queue_a_whole_job`) |
| The level's check is readable now | The check cannot be read or could not look | The offer is level 5 for this pass; the reason is on the page; the first read is offered first |
| A level 1 test reads red now | The test reads green | The work may be done: run the ticket's outcome check; if it holds, hand the ticket to closure with that reading; start no builder |
| The item is not held, off, blocked or claimed | A hold, a `pipe off`, a block, a live claim | The offer stays with its pipeline; the page shows the hold and who lifts it |
| Bundle members are all on offer | One member is closed, held or claimed | The bundle is offered without that member; the Workshop forms it again on its next pass |
| The provider order names a provider that exists on some machine | The order names a provider whose route is down everywhere | The job waits for that provider; it never falls to another provider (today's `codex_orders_never_fall_back_to_claude`) |

### 6.2 Decider to launcher: the placement

Crosses: attempt key, item or bundle members, machine, provider, model, effort, account pool, clone rule, brief path,
the checks to run at the end, the reason for the choice and for each candidate that lost.

How the decider chooses, for each offer in priority order:

1. Make each triple of machine, provider and account that exists.
2. Remove a triple at its first failed gate, and keep the reason: a reservation; a route down; a rung under the
   floor; a missing tool; a machine brake; an account at its line; a blind boundary (the provider session made the
   work); a pinned game or session on another machine.
3. Among the triples left, prefer the pool whose allowance is nearest to expiring unused (Burn Mode and the
   earliest reset), then the provider with the most room, then the stable order of the lane.
4. Form the bundle with the provider in mind: the Workshop proposes members; the decider cuts the bundle to the
   largest size that the results record shows this provider finished for this kind, and offers the rest again. With
   no record, the bundle is sent whole.
5. With no triple left, record a wait with the first gate that would open it.

| Assumption to test | Error | Route |
|---|---|---|
| One claim for each item across machines and providers, taken with the pending send | Two starts of one item | The second start reads the claim and stops before any work; the page names both (the router's claim store) |
| The launcher acknowledges the attempt key | The acknowledgement is lost | Look up the prepared unit or job by the key; wait and reconcile; a timeout alone never frees a claim |
| The provider's program and sign-in are present on the machine | Program missing, sign-in missing or revoked | Mark the route down (provider, machine) at the FIRST failure, with the cause; return the job to offer; ring one alarm with a fixed item id; a probe each pass opens the route again when it reads ready |
| The machine has room | Load line, disk floor, clone pool | Try the next triple; these are brakes and are never passed |
| The account pool has room at pickup | The pool reached its line between the choice and the pickup | No start; return to offer; no trial is spent |
| The model and effort exist for that provider | Unknown model id or effort | A fault of form: the launcher answers with the valid names; the decider corrects and sends again in the same pass |

### 6.3 Launcher to the world: the run record

One record shape for the three providers, written by one thin launcher that calls the three existing ones:
unit, attempt key, item, provider, model, effort, account pool, machine, clone, brief, start time, the provider's
session id, the Augur session path, the transcript path, state. `detached_helper.py launch` becomes a caller of
the decider: a hand launch states the job and may pin a provider with a reason; the placement and the record are
the same as for any start.

| Assumption to test | Error | Route |
|---|---|---|
| Each provider gives a session id that joins the Augur record and the transcript | No id (a bare shell; an `agy` job with no conversation id) | Record `session: unknown`; sign of life falls back to the job folder's progress file; the page says which read is in use |
| The run shows life: the Augur record or the transcript changed | Silence | The existing silence rule, with the reading taken from Augur for Codex and `agy`; a silent run is asked for a sign, then stopped by its unit, and the job returns to offer as `void_system` |
| A job has no wall-clock limit | A limit cuts healthy work | The limit lints of 2026-12-07 refuse such a limit at `./publish`; a cut run is `void_system` and spends no trial |
| The spend stop of the run is set from outside | The provider reports no usage (`agy`: unmeasured) | Spend reads UNMEASURED for the run; the pool reading from Augur still meters the account; the run is not stopped for an unknown spend |

### 6.4 Run to decider: the result

Crosses: the end record in one shape: attempt key, end state, the outcome check's reading, shas, unanswered filing
refusals, the progress note, usage, the cause class when the run did not finish.

End states and their routes:

| End | Meaning | Route |
|---|---|---|
| landed, check holds | The work is on origin/main and its check reads green there | Closure by the pipeline; a results row |
| returned whole | The work is finished in the clone and waits to land | The lander takes it; the claim stays until the landing or a proof that it is not due |
| check red | The run ended and its check still reads red | Escalation, section 7 |
| set down, refused | The filing judge refused the hand-off and the run ended | Escalation, section 7, with the judge's next act in the brief |
| set down, accepted | A filed ticket with test-2 evidence | The new ticket is offered; a results row |
| system fault | Killed, cut, never started, program missing, sync failed, account end | `void_system`; no trial spent; return to offer; the cause class counts toward a route down (three of one cause on one route in an hour mark it down) |
| form fault | A missing flag, a stale stamp, a name | Repaired where found; never an end state of a job |
| no end record | The unit ended and wrote nothing | Reconcile from the unit's exit and the clone; if the clone holds unlanded commits, the lander reads them; else `void_system` |
| late result | A result arrives for an item that was placed again | The first accepted landing wins; a late result is kept as an artifact and never lands twice |

| Assumption to test | Error | Route |
|---|---|---|
| The outcome check is run by the decider's end step, not taken from the run's words | The run says done and the check is red | The end state is `check red` |
| The check itself can fail | The check is wrong (red on correct work, or cannot go red) | The run that finds it repairs or removes it in the sitting (`CLAUDE.md` §Touching code has a cost); the job is not escalated for a wrong check |
| A result names the revision it was built on | Main moved under the work | The lander rebuilds on the tip and runs the checks that the change touches; a conflict returns the job to the same provider with the conflict as its brief |

### 6.5 Accounts to decider: room and Burn Mode

Crosses, from the account plan and Augur: for each pool its percent left, its line, its reset, the reading's age,
Burn Mode, the live login of each machine.

| Assumption to test | Error | Route |
|---|---|---|
| A reading is fresh | Stale, missing or from before a reset | The pool has no proven room: use another pool; ask the existing refresh path for a new reading even with no ready work; the page shows the age |
| Two machines on one login share one pool | Counted twice | One row and one admission total for each pool id |
| The line that binds is the plan's line now | A dated line expired or was set mid-run | Read the plan revision at pickup; the placement names the revision |
| The decider never changes a login or a line | Waiting work that only a switch would serve | The demand line (section 9) goes to the Conductor; the decider waits |

### 6.6 Control store to decider: holds, stops, reservations, the floor table

Crosses: mod holds, `pipe off`, game holds, the game work pause, provider reservations, the floor table, the rung
table, the bundle sizes, the route-down marks.

| Assumption to test | Error | Route |
|---|---|---|
| The control revision is read at choice and again at pickup | The store changed between them | The pickup's reading wins; a newly held job gets no start |
| A remote machine's copy of the store is current | The copy lags | The pickup asks the authority on Archmagi; if it cannot be read, no start on that machine and the job goes to a machine that can read it |
| A reservation carries its evidence, date and the guard's path | A guard refuses a provider with no reservation | `./publish` refuses the guard (a new lint: a branch on a provider name names a reservation id); the page lists the guard as a defect |

### 6.7 Decider to the Conductor

Only these reach the Conductor: the daily review (section 8); the demand line (section 9); a route down that no
probe opened in a day; a job whose ladder is spent (section 7); a pattern that the review rules name. Each comes
as one hand-off record (`handoff_record.py`) with the outcome at risk and the smallest act.

## 7. Effort and escalation

- **Start.** The floor table gives the rung. The model's start effort is its row in `effort.py`.
- **A step is triggered only by a reading**: `check red`; `set down, refused`; the same fault key twice, or two
  fixes that undo each other; a fresh reader that found a significant thing in the run's fix. A run's own request
  for more effort is not a trigger.
- **The steps, in order.** (1) Effort up, same model, same session where the harness can resume. (2) A different
  provider on the same rung, fresh, from the progress note. (3) The next rung, fresh. (4) At the top rung, one
  hand-off record to the Conductor with the notes of every step.
- A step is a continuation of the same job: it spends no counted run of a mod stage and writes no failed run on
  the ticket. The results record keeps the steps, so "landed at the first step" and "landed at the third" differ.
- A blind role does not climb: its verdict is calibrated for its model and effort.
- A system fault is never a step. The same model takes the job again.
- A step never crosses a reservation, an account line or a machine brake. If the next step has no route, the job
  waits for one and the page says which.
- `left_open_continue.ladder_step` becomes this policy for all three providers; "a model of no tier" no longer
  exists once the rung table names every model in use.

## 8. The results record, the daily review, the ladder

One row for each job at its end (a file of rows under `infrastructure/state/`, written by the decider's end step):

what: kind, level, reach, route, bundle size, mod or component; who: provider, model, harness, effort, machine,
pool; outcome: the end state; cause class when not landed, split into **system** (program missing, cut, sync,
account end, machine) and **work** (check red, refused set-down, circle); steps taken; after landing: did the
fresh reader find a significant thing, did a later fix touch the same lines within 14 days; cost: wall time and
weighted tokens (UNMEASURED where the provider gives none).

The daily Conductor review (`roles/conductor_cards/`, one new card; started by the Conductor's scheduled check):

- One table for each kind and level: for each provider and model, the count, landed at the first step, landed
  after steps, work failures, system failures, median wall time, weighted tokens.
- A cell under 20 jobs shows its count and no rate. No ranking is drawn across kinds.
- The review lists each route that was down, each reservation with its age, each cell where work failures repeat
  with one cause.
- The Conductor decides: switch a provider off for a kind (a reservation, with this evidence), change a rung, change
  a bundle size, or nothing. Each decision is a control-store act with its reason.
- When a pattern holds, the Conductor writes it to the fleet ladder file in Lodestar with the numbers.
- The data is biased: the decider sends the more checkable jobs to the lower rungs. The review states this on its
  face. Paired trials (section 10) are the cure when wanted.

## 9. The demand line

Each pass, the decider writes for the account plan's page and for the Conductor: the jobs that wait and the first
gate that would open each; the jobs that only one provider can take, with the reservation; the allowance at risk
before each reset. The account plan reads it and changes nothing by it. A change of the plan stays the
Conductor's act (`./acct`).

## 10. Useful work for allowance that is about to expire

A standing list, one file in the control store's care, each entry a generator of small jobs. An entry must be
safe to drop midway, land value in small units, and make no review pile for the user.

Entries at the start: blind reads of flagged or unread code; art redraws of borderline cases (Codex allowance
only); paired trials on a recent level 1 or 2 job where a cell is thin; stale design documents read for
contradictions; old tickets read for stale, irrelevant or harmful ideas; system logs read for performance and
tuning work; the first read of waiting tickets, with their missing acceptance tests written; calibration of each
judge on another provider's model; planted faults in our own checks; boundary pages for code on a mod's next-step
path; past transcripts read for unfiled lessons and unhomed words of the user; rules checked against code.

When Burn Mode reads on for a pool, the decider places jobs from this list on that pool after all other ready
work. Operations gets one alarm when Burn Mode is on and the allowance at risk did not fall in two passes. The
Conductor adds and removes entries.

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

Hooks on the subagents that each harness spawns; MCP and web tools; whether Augur's tap on the same event still
records a session when a second hook is installed (slice 7 reads that tap, so slice 14 tests it first).

## 12. Roles and judges on any provider

- Each role file gets a provider setting in the control store (Designer, blind round, examiners, coverage judge,
  walk brief, Test Pilot, bridge drivers, Operations). The role's brief names tools by what they do; a small
  adapter for each harness maps them.
- A judge family's calibration row is keyed by family and model. A judge may run on any model whose row reads
  CALIBRATED. The planted cases are the same for every model.
- The calibration of each family on Gemini and on Codex is on the expiring-allowance list and may be started by
  hand. A family that fails on a model gets a reservation with that run as its evidence. The art judge stays on
  its current model until its row for another model reads CALIBRATED.

## 13. Switch-on

- One setting in the control store, `decider.binds`, off or on. On: every launcher refuses a start that carries
  no placement of the decider, and says how to get one. Off: the launchers act as today.
- It goes on for every lane on one day, after the slices of section 14 pass their tests and one replay of a
  recorded day (the router's replay) places every recorded job without a wait that the day did not have.
- Before the switch, the plan log that the router writes since 2026-12-07 is read against real placements for
  the jobs of at least one day (`RIMMANDRAKE_MEASURE_ROUTER_PLAN_AGAINST_REAL_PLACEMENT`). A disagreement is
  classed: the decider is wrong (fix), or the old lane is wrong (expected).
- A canary job of level 1 for each provider and machine runs each day; a canary that does not land marks the
  route down by the rules of 6.2.
- Undo: the one setting. Live claims are reconciled before the old lanes take offers again.

## 14. Offline simulation: yes

The decider is a state machine over offers, rooms, claims and results. The real code runs against a fake clock,
fake machines, fake meters and fake launchers (the router's simulator, `design/specs/2026-12-01-router-simulator`).
Each error row of section 6 is one simulated case that must end on its route. The replay of recorded days checks
the copy of the world against live readings.

## 15. Build slices (each a ticket for Gemini, level 1: its test is red first)

1. The offer carries level, reach, kind and route; the first read records them. Test: offers of each level from
   fixture tickets; a ticket with a green level 1 test goes to closure.
2. The floor table and the rung table in the control store and `effort.py`. Test: each cell of the table; an
   unknown model is a fault of form with the valid names.
3. Reservations in the control store, the refusal that prints them, the lint on provider branches. Test: a guard
   with no reservation is red at the lint; Codex-only art and Gemini-only audio pass.
4. Open-by-default choice with capacity ranking and bundle cutting; replaces the router's allow-list. Test: the
   candidates and reasons for fixture rooms; a provider order never falls back.
5. Route down at the first failure, its probe, its one alarm. Test: 110 missing-program starts become one mark,
   one alarm, and the jobs placed elsewhere.
6. One run record and the thin launcher over the three launchers; `detached_helper.py launch` calls the decider.
   Test: one record shape for a start of each provider; a hand launch with a pin.
7. Sign of life from Augur for Codex and `agy`; the join from a job to its Augur session. Test: a silent fixture
   session; a session with no id.
8. One end record and the end step that runs the outcome check; the end states of 6.4. Test: each end state from
   a fixture run; a late result never lands twice.
9. The escalation policy for three providers in `left_open_continue`. Test: each trigger and each step; a blind
   role and a system fault do not climb.
10. The results record and the daily review card with its tables. Test: rows from fixture ends; a cell under 20
    shows no rate.
11. The demand line and the expiring-allowance list with its Burn Mode placement and its alarm. Test: Burn Mode
    on with ready reserve work; allowance at risk not falling rings once.
12. Provider settings for the roles; calibration rows keyed by family and model. Test: a role launched on each
    provider in fixture mode; a judge refused on a model with no CALIBRATED row.
13. `decider.binds`, the launchers' refusal without a placement, the canary, the undo. Test: the simulated day;
    undo with a live claim.

14. The `Stop` hold, its three adapters and the start canary (section 11). Test: for each harness's answer form,
    a fixture job with an unanswered refusal is held and one with none ends; a hook that crashes fails the
    canary and the job does not start; the Augur tap still writes its session record with the hold installed.

What this page replaces in `design/specs/2026-12-01-work-router/design.md`, to be deleted there when slice 4 lands:
§Work each provider can take (the allow-list); the provider rule in §One decision for each work step ("prefer
Codex on jobs in its current lane"); "A Gemini run uses the Work Desktop"; §Build order for Codex. The scope limit
"it does not take game, bridge, stage or review authority from the pipelines" stays: the decider places a start;
the pipeline still says what is ready and what passed.

## 16. Not known, and not decided

- The rung of each Gemini and Codex model (a guess until the results record speaks).
- Whether `agy` reports usage for a run; whether an `agy` job has a session id that Augur's record carries.
- The join from an Augur Codex session to a job (the working folder may give it).
- Whether a judge's calibration holds on another provider's model.
- Hooks on subagents, MCP tools and web tools (11.4).
- How a Stage 6 live game role is placed on a provider other than Claude: the bridge tools are plain commands, so
  no reservation is assumed; the first trial is a real job.
