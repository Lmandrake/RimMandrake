# One decider: the work bundle, the machine, the model and the account for every start

Design Version 0.2.0 of the decider. Written by the Conductor from the design talk with the user of 2026-12-07
(ledger item `RIMMANDRAKE_DESIGN_WITH_THE_USER_THEN_COMMISSION_ONE_DECIDER`, which holds the user's words). Order of work
that the user set: the Conductor writes this page; Codex gives it a deep review; Gemini builds it in slices, each
with its test.

Version 0.2.0 (2026-12-07) merges Codex's deep review, kept beside this page as `codex_review.md`. Sections 3 to 9
and 12 to 16 are Codex's replacement text, read and accepted by the Conductor, with the changes that this page
names in place. Sections 1, 2, 10 and 11 are the Conductor's. The review's findings 1 to 7 give the reason for
each replacement.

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

## 3. The words and the ownership rule

- **Job**: one pipeline obligation, identified by project, item, step and a
  pipeline-issued generation. A source revision change alone does not create a
  second obligation.
- **Offer**: a versioned description of a ready obligation and its acceptance
  contract.
- **Attempt**: one authorized start. Every start, including a resumed or
  escalated start, has a unique attempt key.
- **Placement**: an attempt's exact bundle members, machine, harness, model,
  effort, account pools and launch grant.
- **Claim**: durable ownership of the job and its declared exclusive resources.
  A bundle takes all member claims atomically. Sequential steps transfer
  ownership; they do not independently take overlapping claims.
- **Route down**: a scoped exclusion with a cause, recovery probe and alarm.
  Its scope may be a machine, provider on a machine, credential, pool or
  capability.
- **Unresolved execution**: a start may have happened or may still be running.
  Silence, an expired lease or a missing acknowledgement does not prove otherwise.

The router's claim store and route journal remain authoritative. There is one
enforced apply writer. A replacement writer fences the previous writer before
issuing grants.

The normal lifecycle is:

offered -> prepared -> start_authorized -> running -> result_held
-> landing_or_handoff -> done

There are also explicit waiting, execution_unknown and cancelled states.
Every nonterminal state records an owner, the last evidence, and the next
observation or action. A durable wait remains the decider's responsibility even
when the pipeline supplies the event that will reopen it.

Claim, attempt and pending send are committed together. A crash replays the same
attempt key. The launcher durably deduplicates that key before executing.
Cancellation and pickup compete against the same durable launch record.

A claim is released only after terminal disposition, proof of no start, or a
durably accepted ownership transfer. Release and creation of any required retry
are one transaction. Unknown execution retains its claim and recovery ownership.

Each mutation door, including landing and supported external tools, verifies the
current attempt's authority. If an external action cannot be fenced or reconciled,
the job is not placed again while the old execution is unknown.

The pipeline continues to own readiness, dependencies, passage and closure.
The decider owns placement and recovery of placement. This change gives the
decider no new game, publication, account or review authority.

## 4. The evidence and effects that set the floor

### 4.1 What classification can establish

Classification is a deterministic reading of a structured, versioned acceptance
contract supplied by an authorized pipeline or first read. It does not prove that
a test expresses all of the user's intent.

The contract names:
- the required outcomes and their check commands or verdict schemas;
- the source, reference and check revisions;
- the expected pre-work reading, where applicable;
- the check environment and the distinction between FAIL and COULD_NOT_LOOK;
- the evidence supporting coverage of significant failure consequences;
- any required independent reader or human acceptance;
- the authorized effects and mutation permissions.

A maker may propose a repair to a wrong check in the same sitting. The repair is
validated under the pipeline's check-change rule before that check can establish
success. Removing or weakening a check cannot itself establish success.

### 4.2 Verification levels

| Level | Declared evidence | Required machine reading |
|---|---|---|
| 1 | A reproducible failing acceptance check for a stated behaviour | The pinned check produces the expected assertion failure before work, not an environment or invocation failure |
| 2 | A validator, build, schema or regression check that constrains the result without proving the full intent | The check runs successfully against the specified input and environment |
| 3 | An independent calibrated judge and reference | An applicable current calibration exists for the exact judge configuration |
| 4 | An independent reader with an explicit rubric but no applicable calibration | The reader can inspect the artifact and return the required verdict |
| 5 | Person/world acceptance, or an explicit absence of sufficient verification | The acceptance owner or missing-evidence reason is recorded |

An unavailable check is COULD_NOT_LOOK. It does not become a semantic failure or
automatically turn into level 5. The decider first uses the named repair or refresh
path. If the offer lacks a usable acceptance contract, it creates one deduplicated
first-read job and retains the original obligation in waiting.

First reads use a fixed contract: produce the required offer fields with source
evidence, or return an explicit unresolved field. They cannot recursively create
another identical first read. Unresolved intent goes to its acceptance owner;
recoverable access or invocation faults follow their recovery rule.

Where a job has several required outcomes, the floor covers every outcome and
every significant consequence not covered by those checks. A strong check on one
outcome does not cancel weak verification of another.

### 4.3 Reach

Reach describes authorized effects and containment, not a tool's name.

| Reach | Meaning |
|---|---|
| clone | Effects remain in a disposable job clone or artifact store until the required independent landing gate accepts them |
| main | The work can change shared inputs, a gate, judge, limit, calibration or control policy |
| outside | The work can mutate a game, account, machine, installed artifact, message destination or another non-git resource |

Read-only account or game inspection does not acquire outside reach merely from
using the same command family as a mutating operation. Mutating permissions are
declared and enforced. A job that can change a gate, judge or limit has main reach
even when the edit begins in a clone.

### 4.4 Initial floor policy

This is an initial policy, not a measured claim about model quality.

| Level | clone | main | outside |
|---|---|---|---|
| 1 | rung 1 | rung 1 with an independent reader | rung 2 with an applicable effect gate |
| 2 | rung 1 | rung 1 with an independent reader | rung 2 with an applicable effect gate |
| 3 | rung 1 | rung 2 | rung 2 with an applicable effect gate |
| 4 | rung 2 | rung 2 | rung 3 with an applicable effect gate |
| 5 | rung 2 | rung 3 | rung 3 with the named acceptance owner and applicable effect gate |

A higher rung is not a substitute for a missing permission, independent gate,
rollback, or reconciliation mechanism. An outside action without the required
effect gate waits for that gate.

The floor is the maximum of the table's minimum and all applicable safety,
independence and reservation requirements. A bundle uses the maximum member floor,
the union of effects and tools, and the intersection of permitted placements.

The control store holds the dated floor policy and its evidence. `effort.py`
holds the versioned catalog of exact model identities, supported efforts,
starting efforts, rungs and finite escalation successors. No other file restates
that catalog.

Rungs at the start (a guess; the results record corrects it; the ruling stays in the fleet ladder file,
`~/dev/Lodestar/claude/rules/subagents.md`): rung 1 holds Sonnet, the Gemini model that `agy` runs by default and
the Codex model at its default effort; rung 2 holds Opus and the top Gemini and Codex models at high effort;
rung 3 holds Fable 5.2. A reserved job whose provider has no model on the rung that its floor names (art, which
only Codex makes, at rung 3) takes that provider's top model at its top effort; the feasible ladder of section 7
ends there.

Harness, model provider and quota pool are separate identities. This matters
where `agy` carries models from several providers.

A blind boundary requires a separate authorized run that did not make the work,
the required withholding of prior findings, and the role's independence rule.
Changing provider does not waive those requirements.

## 5. Job kinds and work routes

Kinds remain learning tags and do not confer provider eligibility.

Building: code fix with a failing test; new code build; mod content build; art
making.
Thinking: system design; game design text; system debugging at pipeline level;
data analysis and interpretation.
Judging: fresh code read; gate verdict; visual inspection; audio inspection.
Driving: live game driving.

Unknown kind does not stop a job. It is recorded as unknown.

The first read records Tweak, fast add, ticket or full pipeline from the work's
actual requirements. The landing doors retain their own refusals. A run finding
that the work exceeds its route proposes a route change on the same obligation.
The pipeline accepts that change and the decider rechecks its floor, permissions
and placement before work crosses the new boundary. No new ticket is required
merely to change route.

## 6. The joints

### 6.1 Pipeline to decider: the offer

An offer carries:

- stable job identity and generation; offer, item, source and dependency revisions;
- step, priority, ready time, kind and work route;
- required outcomes and the versioned acceptance contract;
- verification level with its evidence, reach and permitted effects;
- files, artifacts, mod and required tools;
- exclusive resources, machine/game/session pins and independence provenance;
- any explicit provider order and its authority;
- proposed bundle members, each with its own complete offer.

The decider validates the offer before taking a claim.

| Case | Action |
|---|---|
| Filing or dependency state is unpublished | Refuse without a claim; name the publication required |
| Outcome already holds on the current required revision | Durably hand the evidence to pipeline closure; start no builder |
| Level-1 pre-check is green but the full outcome does not hold | Reclassify or repair the offer; do not infer completion from one test |
| Check cannot run | Record COULD_NOT_LOOK and execute its named recovery; retain the obligation |
| Check contract is missing | Offer one first read and retain the original obligation |
| Hold, block, pipe-off or claim exists | Keep a visible wait with its current authority and next event |
| Dependency is terminal but still listed as blocking | Ask the pipeline to resolve that dependency against its current state |
| Bundle member is unavailable or incompatible | Re-form a valid bundle; retain every excluded member as an individual offer |
| Provider order is unknown or malformed | Record a configuration fault and the named repair; never substitute a provider |
| Ordered provider has no open route | Wait for that provider with the route cause and recovery event visible |

### 6.2 Decider to launcher: placement and pickup

A placement names the attempt key, job generation, exact member set, machine,
harness, model, effort, all binding pools, clone rule, brief and artifact references,
acceptance contract, offer/control/account revisions, and the choice and exclusion
reasons. It carries an authenticated single-use grant.

For offers in pipeline priority order, then ready time and stable identity:

1. Enumerate exact supported machine/harness/model/effort/pool candidates.
2. Apply reservations, verification dependencies, floor, capabilities, machine
   brakes, account gates, independence and resource pins.
3. Rank eligible candidates by measured allowance at risk: Burn Mode and reset
   first. Use comparable measured usable capacity only where available. Do not
   compare raw percentages across unrelated pools. Break ties by the configured
   stable order.
4. Form only compatible bundles. An unknown provider/kind combination starts with
   one member. A configured bundle ceiling needs dated evidence; the largest
   historical success alone does not establish it. Check each member separately.
5. Atomically claim the members and resources and persist the attempt and pending
   send. Continue considering other offers when one offer has no eligible route.

At pickup, the authoritative service rechecks readiness, outcome, source,
dependencies, control, room, login and every account gate. It serializes grant
consumption against control changes.

A hold ordered before grant consumption prevents the start. A hold ordered after
consumption follows the explicit live-run stop policy. This ordering is recorded;
a disconnected worker's stale copy cannot authorize pickup.

The launcher durably records consumption before execution. Repeated delivery of
the attempt key returns its existing status. Lost acknowledgement causes lookup
and reconciliation, never a new attempt.

| Case | Action |
|---|---|
| Program missing | Prove no start; immediately exclude provider/machine, invalidate its unconsumed grants, re-offer unpinned work, and open one route incident |
| Credential missing or revoked | Exclude the affected credential/pool route; try another permitted route after no-start proof |
| Machine brake or account gate closes | No start; release unused admission resources and re-offer |
| Model/effort name is invalid | Apply a versioned deterministic alias repair if one exists, then revalidate all gates; otherwise block that configuration |
| Identical form refusal repeats | Do not resend unchanged input; retain a repair obligation |
| Authority cannot be read | No new start on that machine; try another eligible machine |
| Start status is uncertain | Retain the claim in execution_unknown and reconcile |

### 6.3 Launcher to the world: run record and supervision

All harnesses use one durable record shape:

job identity and generation; attempt and fencing key; placement/grant revisions;
bundle members; machine; harness and exact model/effort; account pools; unit and
supervisor identity; clone and brief; start authorization and observed start times;
provider session ID where available; Augur and transcript references; progress
reference; state; last observation and its source.

The record exists before execution. Provider session IDs enrich it; they are not
its primary identity.

Each adapter implements start-by-key, lookup-by-key, cancellation, terminal/no-start
proof, receipt replay, and a supervised heartbeat. Where no provider session ID
exists, the adapter writes and exposes a progress record. A missing fallback writer
is an adapter fault, not proof of agent silence.

The liveness policy distinguishes stale telemetry, a live process without observed
progress, and a confirmed dead process. Recovery thresholds are configured with
their evidence. Asking for a sign requires a supported delivery and response path.
No retry follows a stop until its disposition is confirmed or the old attempt is
effectively fenced.

Jobs have no whole-run wall-clock cutoff. Individual command timeouts and external
spend stops retain their explicit danger, evidence and disposition. A timeout that
cuts healthy work is repaired before the identical launch is retried. Publish lints
supplement runtime configuration checks.

Unknown run usage remains UNMEASURED. It does not erase measured pool usage.
The account plan owns live-run spend stops and account transitions.

### 6.4 Run to decider: results, landing and handoff

A result carries job identity/generation, attempt/fencing key, receipt ID, sender,
base and result revisions, artifact reference and digest, check-contract revision,
verdict and evidence, unanswered filing refusals, progress, usage and cause class.

Receipt application is idempotent. The end step verifies provenance, permitted
paths and the current acceptance contract. It runs checks independently of the
maker's assertion. COULD_NOT_LOOK is not FAIL. An unanswered required filing refusal
prevents a successful handoff.

| Reading/state | Action |
|---|---|
| Current authorized result landed; full outcome holds | Durably transfer to pipeline closure and record its acceptance |
| Work complete in clone | Enter result_held and create a durable lander obligation; retain ownership until accepted transfer |
| Work check fails at completed handoff | Record a work failure and apply section 7 |
| Required reader or human verdict is pending | Retain an acceptance wait with its owner and next event |
| Filing handoff refused | Repair the named form/contract fault, or escalate a completed work failure; distinguish the two |
| Filing handoff accepted | Atomically record the successor identity and durable offer before releasing the parent |
| Confirmed system failure or no start | Preserve actual spend; create a retry only after disposition proof and the cause's recovery rule |
| End record missing | Reconcile supervisor, exit status and artifacts; uncertain execution remains execution_unknown |
| Old-attempt result | Retain as history/artifact; it has no current landing or external-mutation authority |
| Main moved | Recheck current need and contract, then offer the required rebase/repair through the decider |

Landing atomically verifies current attempt authority and current obligation before
accepting the result. Concurrent main movement uses the normal compare-and-update
landing rule and reruns required checks. A stale artifact may be adopted only by an
explicit current-attempt transfer with fresh validation.

A wrong check is a check-contract fault. Its repair may occur in the same sitting,
but independently validated contract revision is required before it can prove
success. It is not evidence for model escalation.

### 6.5 Accounts to decider

Each account fact names pool identity, all binding windows, effective line and plan
revision, reset/window identity, sample source/time, freshness status, live login,
Burn Mode and pending/running exposure. One shared pool has one admission total.

Stale, missing and pre-reset readings request the existing refresh independently
of ready work. A failed refresh remains a visible recovery obligation. Unknown
room does not authorize automated admission except under an explicit existing
permission recorded with the placement.

Pending reservations are counted once and are not double-counted against usage
already included in a meter. Where estimates are unvalidated, use the existing
concurrency/admission safeguards and show exposure as UNMEASURED.

Crossing a line closes new admissions. The account plan owns checkpoint, stop,
drain and login actions for live runs. A later plan revision does not silently
cancel a previously requested stop disposition. Replacements and continuations
re-enter current admission gates.

Waiting work that requires changing a login or line produces the demand handoff.
The decider does not make that policy change.

### 6.6 Control store to decider

Control facts include holds, pauses, stops, dependencies, reservations, floor and
model catalogs, bundle ceilings, route incidents and their revisions.

The authoritative pickup ordering in 6.2 decides whether a start preceded a control
change. Remote copies are advisory until that ordering is confirmed.

Reservations name authority, evidence, effective scope, date and enforcing guard.
Runtime refusal includes the reservation ID. An undocumented provider refusal
creates a guard defect and a repair obligation. A static lint checks declared
policy guards; it is not the runtime enforcement mechanism and does not forbid
provider branches inside harness adapters.

### 6.7 Recovery, alarms and the Conductor

Every nonterminal obligation has an owner and next action. A recovery action runs
only under its named authority and only when its input or evidence changes.

Route incidents have stable IDs, occurrence counts, last evidence and recovery
state. Deterministic capability failures close the route immediately. Transient
faults use cause-specific retry/backoff policy. A successful readiness probe opens
admission; it does not pretend that unresolved old attempts have ended.

Unresolved execution, stalled handoffs and failed recovery actions receive visible
incidents before the daily review. Their alarm thresholds and recipients are
configured and evidenced; they are not whole-run kill limits.

The Conductor receives only decisions requiring judgement or authority:
account-plan changes, review decisions, genuinely exhausted feasible ladders,
unresolved acceptance intent, and recovery cases without a known authorized act.

Each handoff uses `handoff_record.py` with a durable ID, recipient, acknowledgement,
outcome at risk, evidence, smallest act and closure condition. A known refresh,
reconciliation, rebase or configuration repair is owned by its recovery path.

## 7. Effort and escalation

The catalog gives each eligible configuration a starting effort and finite ordered
successors. The decider computes the feasible ladder after reservations,
independence and calibration requirements.

A work escalation is triggered by a completed failed handoff:
- an independently observed failed outcome check;
- a substantive filing refusal after required form repairs;
- a confirmed repeated unsuccessful repair or oscillation;
- an accepted significant reader finding that remains after the normal repair
  opportunity.

Expected red tests during construction, repeated diagnostic observations and
duplicate receipts are not new triggers.

The cursor and consumed trigger IDs are durable. A configuration already exhausted
for this obligation is not revisited merely because a new session was created.

The preferred successor order is:
1. higher supported effort on the same model;
2. an untried eligible provider/model at the same rung, fresh;
3. an eligible higher-rung configuration, fresh.

Resume is permitted only while session, host, account and independence rules hold.
Each new start receives an attempt key and passes the decider.

A temporarily closed gate produces a wait with its next event. An unsupported or
reservation-incompatible successor is skipped. If the feasible ladder is exhausted,
send one handoff with all attempted configurations and evidence. Do not wait forever
for an impossible rung.

A blind judge does not change its verdict configuration through this ladder.
An invalid judge execution is retried or replaced only by an applicable calibrated
configuration. A valid rejecting verdict concerns the maker's obligation. Missing
calibration creates a calibration dependency.

System and check-contract faults do not raise model effort. They follow their
cause-specific repair and changed-evidence rules. Repeated system retries remain
visible and cannot become an unlimited invisible loop.

Escalation may remain exempt from the pipeline's counted stage trials, but every
attempt and cost is recorded. The finite escalation cursor is a separate limit.

## 8. Assignment records, results and daily review

The decider writes append-only assignment and lifecycle events, not only terminal
job rows. A materialized job summary joins them.

Each assignment records:
- job/generation, attempt, members and all offer/source/check/reference revisions;
- kind, level, reach, work route, component and pre-assignment size characteristics;
- floor, starting rung, independence and verification dependencies;
- eligible configurations, exclusions and selection reason;
- policy/catalog revisions and assignment probability where defined;
- predictor output, version and uncertainty if the advisory predictor supplied one.

Each attempt records exact harness/model/effort, machine and pools; start/end
evidence; outcome and cause; trigger/cursor; measured cost; usage source and unit;
and time waiting for execution, landing or acceptance.

Intermediate failed providers retain their own outcomes and costs. Pending,
execution-unknown and acceptance-pending jobs remain visible. Unknown usage is
not zero. Weighted tokens are reported only with a valid price/unit mapping.

After landing, append reader findings and later attributed defects. A same-line
edit within 14 days is a follow-up signal, not automatically a failure label.
Record observation windows and incomplete follow-up.

The daily Conductor card reports:
- cohort counts by kind, level, reach and initial placement context;
- per-attempt and per-job outcomes, with initial and rescue providers separated;
- pending/censored jobs, work failures, system failures, landing waits and costs;
- route incidents, aged reservations and repeated causes;
- comparable-assignment coverage and known selection bias.

Cells under 20 completed observations show counts and no rate. Twenty observations
do not establish comparability. Where assignments differ or have no overlap,
provider superiority is unknown. The card may describe conditional observations;
it does not turn them into a causal ranking.

Paired trials remain deferred to the expiring-allowance list. Their assignment and
pair identity will use the same records when authorized.

A Conductor decision to reserve work, change a rung or change a bundle ceiling
records the evidence, scope and date in the control store. Changes to the fleet
ladder file quote those observations and their limits.

## 9. The demand line

Each applied pass publishes all retained waits, not only the first failed gate:
job identity, owner, age, blocked candidates, current evidence, next event/action,
and any exclusive provider order or reservation. The first decisive gate may be
the display summary; it is not the complete recovery state.

Account demand reports allowance at risk by pool and window with its measurement
basis. Unknown values stay unknown. The account plan reads the demand line and
changes nothing automatically. A policy change remains the Conductor's act.

A job reopening after a meter, control, dependency or route event is reconsidered
without requiring a new filing. Missing expected events are owned recovery
incidents.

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
