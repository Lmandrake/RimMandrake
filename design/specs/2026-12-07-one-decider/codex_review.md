The design does not yet specify who owns every unfinished job or when a second attempt is safe. The earlier router supplies some of that contract; several new error routes contradict it.

These findings concern the supplied text. Whether the code already prevents a particular failure is **unknown**. The file-reading list below identifies where I would check; I have not inspected those files.

1. **Interfaces: each joint needs a stronger contract and a complete error route.**

| Joint | Missing input/output assumption | Concrete broken route | Known recovery left unspecified |
|---|---|---|---|
| **6.1 Offer** | The offer needs a stable logical job identity, source/artifact revision, dependency revision, and a structured outcome contract. “Check read red” must distinguish an assertion failure from failure to run the check. Bundles need compatible dependencies, tools, independence rules and per-member outcomes. | A level-1 check exits unsuccessfully because its fixture is missing. Treating that as red admits a poorly specified job at rung 1. Conversely, an unreadable check becomes level 5, but “the first read is offered first” gives neither that read’s identity nor protection against recursively offering another first read. Removing a held bundle member also fails if a remaining member depends on it. | A misspelled pinned provider has no route: the error row covers an existing provider being down, not an unknown name. Validate the name, request the named configuration repair, and retain the job with a visible owner. An unreadable check should trigger the known check/refresh repair before reclassification. |
| **6.2 Placement** | A triple is insufficient: the choice must include an exact model, effort, backend and all binding quota pools. The placement also needs an authenticated, single-use grant tied to the claim and policy revisions. Bundle claims and capacity reservations must be atomic. | “Unknown model → valid names → correct and send again” does not say which replacement preserves the floor, reservation or calibration. It can repeat the same invalid request forever in one pass. “Second start reads the claim and stops” also does not prevent two launchers from both passing a non-atomic read. | A revoked credential for one pool marks the entire provider/machine down, even if another permitted login works. Scope the fault to the failed credential or pool. If no mapping repairs an unknown model deterministically, block that configuration and try another eligible candidate; do not guess a name. |
| **6.3 Run record** | The durable attempt record must exist **before execution**. Each adapter must provide a stable supervisor identity, idempotent lookup, cancellation acknowledgement, and an actual writer for fallback progress. Telemetry freshness and job progress are different readings. | An `agy` run has no conversation ID and no adapter writing `progress`. The fallback reads nothing; “ask for a sign” has no specified delivery path. A healthy run with delayed Augur ingestion can then be killed and re-offered. A publish lint also cannot prevent an already installed launcher or a git subprocess from applying the old 3,600-second limit. | Missing telemetry needs adapter/collector recovery and an independent supervisor probe. Stopping needs confirmation before retry. A repeated timeout needs the timeout configuration repaired; otherwise `void_system` creates an endless restart loop. |
| **6.4 Result** | Results need the logical job generation, attempt/fencing token, exact check contract revision, artifact digest/ref, and a verified sender. End states must cover reader verdicts, human acceptance, pending landing, cancellation and inability to run a check. Handoffs need durable acceptance receipts. | A builder finds its acceptance check inconvenient, removes it “in the sitting,” and finishes green. This destroys the routing premise. “First accepted landing wins” also conflicts with the older rule that old attempts remain history: an old result can arrive after the obligation has changed. Rebase conflicts sent to “the same provider” bypass the decider and can loop indefinitely. | An accepted set-down ticket can be filed but never durably offered; releasing the parent then loses the obligation. A returned result can wait forever for a lander with no scheduled pickup. Both need durable successor work and reconciliation. Missing end records with uncertain remote execution must remain unresolved, not become automatic retries. |
| **6.5 Accounts** | Freshness needs a policy threshold, sample source, source time, reset/window identity and all binding windows. Admission must include running and pending exposure once per pool. “Percent left” across providers is not comparable capacity. | An account crosses its line during a live run. Re-reading the plan **at pickup** cannot enforce a newly issued stop on that run. After an account-end fault, “same model takes the job again” can repeatedly hit the closed pool. | Stop new admissions, preserve the account plan’s stop disposition, checkpoint or stop through its existing actuator, confirm the attempt’s disposition, and retry only through an open permitted route. Failed refreshes also need a retained owner and alarm; repeated refresh requests alone are not recovery. |
| **6.6 Control store** | Define the authority, revision ordering and exact point at which pickup becomes a start authorization. Specify what a later hold means for a consumed grant and for a running process. | A worker reads revision 10, then revision 11 holds the job, then the worker spawns. “Pickup’s reading wins” does not define which event won. A provider-name lint cannot enforce reservations against dynamic dispatch, and it will also flag legitimate provider adapters unless its scope is restricted. | A stale worker must wait or move the unstarted job to a reachable machine. A guard refusal without a reservation needs a runtime defect record and a repair job; a future `./publish` lint does not repair today’s refusal. |
| **6.7 Handoff** | A handoff needs a durable ID, recipient, acknowledgement, next action, retry rule and closure condition. The page must identify an owner for unresolved states before the daily review. | A machine disappears after pickup and never returns. No route-down mark is required by 6.3, no terminal receipt exists, and the one-day route-down handoff may never apply. The claim can remain indefinitely without an alarm. | Reconcile machine/supervisor status, recover receipts, and fence the old attempt before retry where fencing is supported. For recurring sync or form faults with a known repair, run that repair or wait for changed evidence; do not send the case to the Conductor merely because retries accumulated. |

Several additional interface defects have concrete consequences:

- **Hard pins and the route-down test contradict each other.** Slice 5 expects all 110 missing-program jobs to be placed elsewhere. A Gemini-pinned job must instead remain waiting for Gemini under 6.1. Test pinned and unpinned jobs separately.
- **Bundle formation happens too late.** A proposed bundle containing a graphics job and an audio-listening job has no provider satisfying both reservations. Choosing a provider first and then cutting only by historical size cannot produce a valid placement.
- **“No readable check → level 5” conflates ignorance with weak verification.** A temporarily unavailable test service is an infrastructure failure, not evidence that only a person can assess the result.
- **Three failures versus the first failure is contradictory.** Missing programs and missing sign-in are immediate exclusions in 6.2 but become three-per-hour exclusions in 6.4. Fault classification must have one policy.
- **Actual account spend survives `void_system`.** “No trial spent” must never erase quota usage or execution cost.
- **Form faults can be durable job blockers.** Declaring that they are never end states does not give them an owner or recovery action.

The following implementation questions remain **unknown**:

| Question | File I would read |
|---|---|
| Are claims, bundle membership, pending sends and receipts transactional? Does restart reconcile before planning? | `src/RimMandrake/rimflow/work_router.py` and its imported claim/journal store implementation; the store’s path is not supplied. |
| Do local and remote starts deduplicate by attempt key? What proves cancellation or no start? | `rimflow/detached_helper.py`, `run_host.py`, and `gemini_worker.py`; resolve their actual repository paths before inspection. |
| Which callers bypass placement, including resume, judge and manual doors? | `list_dispatch.py`, `codex_lane.py`, `gemini_lane.py`, `maturation_dispatch.py`, `stage_host.py`, `detached_helper.py`, and the existing role launch code. |
| What happens when a live account reaches its line or receives a stop? | `Utils/account_plan.py`, `run_host.py`, and the launch adapters it calls. |
| Who owns returned artifacts and terminal closure? | `outside_review_lander.py`, the corresponding Codex landing code reached from `codex_lane.py`, and `handoff_record.py`. |
| What constitutes silence for each harness? | The lifecycle readers called by `run_host.py`, the Augur producer/consumer code, and the hook research `FINDINGS.md` named in section 2. Their relevant implementation paths are not supplied. |
| Does escalation already have a durable cursor? | The implementation of `left_open_continue.ladder_step` and `effort.py`; their full paths are not supplied. |

2. **State: preserve the earlier router’s uncertainty rules and make every transfer durable.**

A claim timeout must not establish that execution stopped. The earlier design explicitly says this; the new design should preserve it without exceptions hidden in `void_system`.

| Trace | Required transitions | Where the current text permits loss or duplication |
|---|---|---|
| **Machine disappears mid-run** | `running → execution_unknown`; retain claim, record last contact, probe/reconcile and alarm. Retry only after terminal/no-start proof, or effective fencing of the old attempt and its side effects. | Silence is followed by stop-and-reoffer without requiring stop acknowledgement. A disconnected machine can still be working. Conversely, retaining the claim without an unresolved-state alarm leaves the job abandoned. |
| **Late result after replacement** | Old attempt remains historical. Validate its artifact, but only the current authorized attempt may land. Reusing an old artifact requires an explicit transfer into the current attempt and fresh checks. | “First accepted landing wins” leaves the current generation and landing authority unspecified. Preventing a second landing does not prevent the **wrong first landing**, nor duplicate external actions already performed by both runs. |
| **Provider program vanishes while queued** | Check capability at pickup. Prove no start, mark the provider/machine route down immediately, release the unused reservation, and re-offer unpinned work. Pinned work waits with its pin and recovery event visible. | Pre-existing queued grants might continue failing. It is unspecified whether they are revoked, whether their claims are released, or whether program-missing uses the first-failure or three-failure rule. |
| **Control changes between choice and pickup** | Placement records choice revisions. Authority serializes grant consumption against control changes. A hold before consumption prevents the start; a hold after consumption follows the explicit policy for live/authorized work. | Merely reading twice leaves a read-to-execute race and no defined winner. A stale remote copy must not authorize a start. |
| **Account crosses its line mid-run** | Stop new admissions immediately. The account plan owns live-run disposition. Preserve stop instructions across later plan changes. Confirm checkpoint/termination before transfer or retry; retain measured spend. | Pickup checking says nothing about the live run. A later line relaxation can accidentally erase an earlier requested stop—the supplied `stop-before-line` case already demonstrates that danger. |
| **Decider crashes between claim and send** | Atomically persist claim, attempt and pending send. On restart, restore claims and reconcile pending sends before new planning. Resend the **same attempt key** through an idempotent launcher. | The inherited router intends this protection. It is **unknown** whether it is implemented. The new slices do not explicitly test the crash boundaries, so the guarantee can be lost during the launcher rewrite. |

Other concrete loss and duplication points:

- **Accepted set-down:** filing ticket B and releasing ticket A are separate operations unless a durable handoff connects them. A crash between them can leave neither ticket scheduled.
- **Returned whole:** if the lander owns no durable queue entry, the claim can hold forever despite completed work.
- **Bundle trimming:** removing members without atomically retaining their individual offers can lose the remainder. A single bundle result also cannot close members whose individual checks failed.
- **Duplicate end receipts:** replaying `set down, accepted` can file duplicate successor tickets unless receipt application is idempotent.
- **Two decider instances:** “one writer” needs enforcement. An old process waking after replacement must not retain authority to issue grants.
- **External actions:** rejecting a late result does not undo a second `art install`, game action or message. Those doors need idempotency/fencing, or the job must remain unresolved until the old execution is accounted for.
- **Rollback:** changing `decider.binds` to off before old lanes can read and respect all live claims reintroduces the historical duplicate-start cases.

3. **The key: a program can validate declared evidence, but cannot establish its semantic strength from these fields alone.**

| Level | What a program can decide | What the page assumes without establishing |
|---|---|---|
| **1** | A named check ran against a pinned revision and produced the expected assertion failure. | That the test expresses the intended behaviour, covers significant harm, and is not red because its environment is broken. “Intended behaviour stated” is not a machine-verifiable implication. |
| **2** | A build, schema or validator ran and passed. | That the check meaningfully constrains the intended change. An XML parser can pass a syntactically valid definition with the wrong damage value. |
| **3** | A matching calibration record exists and is current. | That calibration applies to this reference, task distribution, judge prompt, model version, effort and harness. The proposed family/model key is insufficient. The offer also cannot know the eventual judge configuration unless that dependency is bound. |
| **4** | A reader is named and lacks an applicable calibration. | That the reader can inspect the artifact and has a meaningful rubric. Naming a reader whose tools cannot open the scene is not verification. |
| **5** | The offer declares person/world acceptance, or lacks usable evidence. | That these are equivalent. Missing metadata, temporary check failure and genuinely subjective acceptance require different recovery paths. |

**Sent too low:** a gate-fix offer carries a red test asserting that Claude is refused for Codex-only graphics. The builder changes the guard to refuse **every** provider. The test turns green. Section 4 sends this level-1/main job to rung 1 and requires no fresh reader. The uncaught harm is a fleet-wide graphics outage. A single red test did not establish coverage of the gate’s permitted cases.

Another instance is level-1/outside: an `art install` test checks that the new sprite exists, while the operation overwrites an original the user kept. The green check does not bound irreversible collateral damage.

**Sent too high:** a job copies the output of a read-only `./acct status` invocation into a report. The offer names an uncalibrated reader, and section 4.2 infers `outside` from `./acct`. Level 4/outside sends it to rung 3. An exact capture with a provenance check needs no judgement about account changes and has no mutating reach. The waste comes from inferring effects from a tool name and accepting an unnecessarily weak declared check.

A ladder router also needs:

- Exact, versioned model/effort identities, supported effort transitions and a finite ordering.
- The **strongest applicable minimum** across verification weakness, uncovered consequence, mutation privileges and mandatory independent review.
- A verified effect/permission boundary. A brief saying “offline” does not contain a run that has deployment credentials.
- Separate harness, underlying model and quota-pool identities, particularly for `agy`.
- Explicit handling of infeasible ladders. Codex-only art cannot climb into a rung containing only Fable 5.2. That is not a temporary account wait.
- A model-selection rule within a rung. The current selection ranks triples but never chooses the model.
- A bundle rule that combines member requirements conservatively.
- Verification dependencies: a maker may be eligible while no applicable calibrated judge is available.
- A first-read bootstrap rule and a repair path for missing evidence.

These additions do not make semantic checkability decidable. They make the dispatch decision reproducible from trusted declarations and observable readings.

4. **Escalation: healthy intermediate work can trigger it, and several stuck states cannot.**

**Healthy triggers:** two fixes can legitimately undo each other during a bisect or experiment. The same fault key can appear twice while a run is collecting evidence. A fresh reader finding one significant defect is the purpose of that review; it need not show that the maker exhausted its current effort. A red check is expected during construction. These readings should trigger escalation only at a defined failed handoff or checkpoint, with evidence that the ordinary repair did not resolve the obligation.

**Missing triggers:** an acknowledged attempt that never starts; a live process updating its transcript without advancing the job; a result parked without a lander; a blind role unable to produce a valid verdict; an unavailable check; an impossible reserved-provider ladder; and indefinitely repeated `void_system` or form repair. These need lifecycle recovery or configuration repair, not necessarily a stronger model.

**Loops:** the text gives no durable cursor, no tried-configuration set and no rule for consuming a trigger once. Claude → Gemini → Claude can repeat “different provider on the same rung.” A duplicate refusal receipt can advance twice. An effort increase can reset on a fresh session. System retries and same-provider conflict repairs have no changed-evidence requirement. Exempting escalation from pipeline trial counts makes a separate finite escalation budget essential.

5. **The results record cannot support the proposed provider comparison as written.**

Suppose Codex fails at rung 1, Gemini fails at rung 1, and Opus lands the job. One terminal row with `provider: Claude`, “landed after steps,” and a step count cannot correctly attribute the failed work, cost or exposure to the earlier configurations. Jobs that remain stuck never produce a row at all.

The missing record is an **immutable assignment record for every attempt**, joined to the original offer: starting floor/rung, check and reference revisions, pre-assignment characteristics, eligible candidates, exclusions, selection rule and assignment probability where one exists. Each attempt then needs its own outcome and cost.

Even this does not remove selection bias. Within the same kind and level, one provider can receive small single-file changes while another gets broad repairs. Deterministic routing can give some candidates zero probability, leaving no comparable observations. The review may report conditional observations; it cannot conclude “provider X is worse” where difficulty or eligibility differs. Say **unknown** there. Keep paired trials deferred as ordered.

Also retain pending and censored jobs in the denominator. A later edit touching the same lines is a follow-up signal, not proof of a defect.

6. **Switch-on: all lanes can switch together, provided the previous day establishes ownership, coverage and recovery.**

The day before must establish:

- An inventory of every managed start door, including manual starts, resumes, landers, judges, game roles and the Work Desktop’s autonomous picker. Every door validates a decider grant.
- One durable authoritative store, enforced writer ownership, migrated live claims and a tested reconciliation path.
- All pipeline adapters and required capability/account readings. Unknown readings produce explicit waits; they do not receive invented room.
- Tested lost-ACK, crash, disconnect, cancellation, late-result, changed-control, shared-pool and rollback cases.
- Actual launch/return canaries for every enabled provider/machine route. Fixture records alone do not establish that `agy`, sign-in, session joining or receipts work.
- A classified comparison against the recorded day. New waits caused by correcting an unsafe old start are acceptable. The current “no wait the day did not have” condition would reject correct enforcement.
- A rollback procedure that transfers authority without releasing unresolved claims.
- No unresolved safety dependency on the open hook ruling. If hooks are absent, required filing and shared-tree gates must still be enforced at their applicable doors.

The single day-after reading should be an **independently reconciled unexplained-job count**:

> **0 unexplained or multiply owned obligations across every active lane, with complete start/receipt coverage and a fresh reconciliation.**

Count an unauthorized start, an ownerless ready job, an uncertain execution without recovery ownership, or a lost handoff as an exception. A wait counts as explained only with a real blocker, retained owner and next observation/action. The reconciler must compare pipeline readiness and machine execution against the journal; counting only journal entries would miss jobs never offered.

That reading establishes the placement and ownership mechanism. It does not establish model quality or economic benefit in one day.

7. **The slices need new prerequisites, smaller boundaries and assertions about effects.**

The main defects in the existing order are:

- **1 precedes its contract.** Check execution, check classification and first-read bootstrap are unspecified. “A green level-1 test goes to closure” is unsafe without the full outcome check.
- **4 combines two decisions.** Candidate selection and safe bundle construction have different invariants and should be separate.
- **5 precedes the lifecycle it must repair.** Route-down handling cannot safely return jobs before the launcher can prove no start or termination.
- **6 is too broad.** Three execution adapters, record migration and every manual-start change are not one boundary.
- **7 assumes an unproven join.** A fixture with a session ID cannot establish the real Codex/Augur join or an `agy` fallback writer.
- **8 combines acceptance, recovery, landing and fencing.** “Never lands twice” can pass even if the stale result lands first and the correct result is discarded.
- **9 lacks a finite escalation representation.** Tests of individual steps will not catch repeated-event advancement or provider cycles.
- **10 needs attempt events first.** Terminal rows cannot be repaired by a review renderer.
- **11 combines demand reporting, job generation, scheduling and alarm lifecycle.** Its allowance test also confuses outside account consumption with useful reserve work.
- **12 combines role settings, tool adapters and calibration contracts.** A fixture launch can pass while the real role cannot use the bridge.
- **13 combines enforcement, audit, canaries, replay and rollback.** The independent audit must exist before it can establish switch-on readiness.

The code size of each proposed job is **unknown**. The replacement list below separates observable contracts and gives each a test that fails for a concrete wrong result.

The section-13 reference to slices in section 14 is **polish**: it should point to section 15.

8. **Paste-ready replacement text follows.** Keep sections 1–2. Replace section 3 and sections 4–8 with the following.

```markdown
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
```

Replace section 9 with:

```markdown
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
```

In section 10, replace the final paragraph with:

```markdown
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
```

In section 11, replace “so no option changes the joints” with:

```markdown
The selected hook option does not change the record schema. It does change when a
violation can be prevented. Under every option, unanswered required filing refusals
block successful handoff in the end step. If a shared-tree violation must be
prevented before mutation, that guard must exist at the applicable mutation door;
an end record cannot provide that prevention.
```

Replace section 12 with:

```markdown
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
```

Replace sections 13–14 with:

```markdown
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
```

Replace section 15 with this dependency-ordered list. All changes remain inert until the global switch:

```markdown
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
```

Finally, replace section 16 with an evidence register rather than treating its unknowns as implementation facts:

```markdown
## 16. Unknowns and the evidence that resolves them

- Exact supported model IDs, efforts and initial rung assignments: catalog
  capability probes plus dated policy; performance remains an initial guess.
- `agy` usage and conversation identity: observed adapter canary and captured
  receipts. Unsupported values stay UNMEASURED or unknown.
- Codex/Augur job join: an observed start-to-session-to-result trace; otherwise use
  the durable attempt identity and supervised fallback.
- Judge transferability: applicable calibration for each exact configuration.
- Hook behaviour: the named research findings and the user's ruling. No required
  pre-mutation protection may depend on an untested hook.
- Non-Claude live-game roles: measured tool capability and preserved game/session
  authority, followed by a real eligible job. No provider-history prerequisite.
- Existing claim, launcher, stop and escalation guarantees: inspect the relevant
  implementations and link each claimed guarantee to its acceptance test.

An unresolved fact either has an explicit safe fallback or blocks only the
capability that depends on it. It never silently becomes proof of room, successful
verification, stopped execution or completed work.
```