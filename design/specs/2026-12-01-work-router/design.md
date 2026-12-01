# Work router design

Proposed on 2026-12-01. Codex builds the first parts. Gemini reads this design next, then Fable 5.2.

## Purpose and home

One program chooses a machine, a provider and an account for each new work step. It records its choice or wait and
the reason. It uses allowance that will expire when eligible work can use it. It gives Codex first call on eligible
work under the owner's 2026-12-01 order. Each pipeline still decides what work is due and what passes.

Start with one router process on Archmagi, in `src/RimMandrake/rimflow/work_router.py`. Keep its decision function
independent of RimMandrake. Keep the work adapters with their pipelines. Maintain one record store and one writer
for route decisions. Use the project control store when its writer is ready. Use a local transactional store
outside the checkout for the first project if that migration is still pending. Choose one store before live use.
A store change uses a drained handoff and preserves every active claim and receipt.

The owner removed RimMandrake's FLEET_NOW page on 2026-11-24. Augur owns the fleet page. Give Augur a versioned,
read-only router snapshot. Put the small Work Router page under Augur's fleet view. Until Augur can consume it,
render the same page locally from the snapshot for review. The sibling repo `MandrakeWorkflows/augur` is outside
this clone. Its reader and page integration need a change there. See the
[existing feed to Augur](../2026-11-24-fleet-now-stevedesktop/boundary.md).

The other home is Augur for both the router and the page. That makes sense when several projects need one
account ledger and one queue across projects. It needs a contract for project offers, claims and receipts first.
A third display option is one small block on Augur's fleet page. Both display options use the same snapshot.
Start with RimMandrake as the only project the router can send. Augur can still supply shared meter facts.

## What each program owns

| Existing code | Router change |
| --- | --- |
| `Utils/account_plan.py` and `./acct` | Read the plan revision, effective lines, decisions, meters and host notices. The plan owns Claude order, switch, drain, reset rules, history and the actuator. The router uses Burn Mode to rank work. Burn Mode stays advice for other readers. |
| `rimflow/codex_lane.py` and its [boundary](../2026-11-27-codex-lane/boundary.md) | Replace its choice of new automatic sends for routed tickets. Wrap its eligible-work check, refresh, build and review doors, result checks, Sonnet lander and recovery. Current code already sends when Codex has room even with ample Claude room. It probes a stale meter even with an empty queue. Keep both rules. |
| `rimflow/list_dispatch.py` | The Workshop ticket lane offers work and checks. Keep its priority, work bundles, blocks, waits, holds, claims, Shape and close steps. Replace placement for adopted offers. A routed item is held out of the old send path while its claim is live. An explicit run-now still uses the lane and its gates. It must respect an existing claim. |
| `rimflow/maturation_dispatch.py` and `stage_host.py` | Keep stage readiness, role, ceilings, releases, resume rules, game claims and result checks. Wrap placement for the offline jobs it already allows on SteveDesktop. Keep game and session routes with the Maturation Pipeline. |
| `rimflow/detached_helper.py` and `run_host.py` | Reuse the local and SteveDesktop launchers, host preflight, item lock, own clone, run record, result and wake. They recheck the picked account before launch. Keep external per-run stops and the host's measured result. |
| `Utils/slot_allocator.py` | Keep its seat allocation, owner overrides, disk brakes and helper pacing. It supplies room and advice. Advisory token pacing and Burn Mode do not become hard routing stops. |
| `rimflow/roles/outside_reviewer.md` and `outside_review_lander.py` | Wrap the Gemini role with a queue and receipts. Replace its search for work in adopted job kinds. Keep independent reads and the Archmagi landing rules. A worker uses either routed offers or the old scan for a given kind. |

The account plan lives under `Utils` in this clone. `./acct` points there. Its code and the latest Codex
boundary take precedence over the older incident in the [starting concept](../../pre_design_concepts/quota_aware_work_router.md).

## One decision for each work step

A pipeline offers a stable project, item and step ID. It supplies the item revision, kind, priority and
outcome check. It also supplies the source revision, files or artifact, independence rule and required tools.
It names any required host, game, session or model. A build and its lander are two steps of the same item.
A bundle uses its bundle ID and all member item IDs. A passed check goes back to the pipeline for closure.
A blocked, switched-off, dated or claimed item stays with the pipeline. A check that could not look keeps
its current lane handling and cannot qualify a new provider. Use the shared start check for the final gate.

For each ready offer, make the possible triples of machine, provider and account. Remove a triple at its first
failed gate and keep the reason. Use the following rules.

1. **Machine.** Match the tools, source, game and session. Check host identity, heartbeat, load, disk, clone room
   and work switches. Use Archmagi for local work and the game and session paths pinned there today. Allow
   SteveDesktop for the Workshop's eligible offline runs and Maturation's allowed offline roles. Keep the
   Workshop remote-first rule and Maturation's Archmagi-first rule. Maturation can use SteveDesktop when
   Archmagi is at its load line and the remote gates pass. First use Codex on Archmagi. Codex on SteveDesktop
   needs the same preflight and an observed build and return before it joins the matrix. A Gemini run uses the
   Work Desktop. Treat Work Desktop and SteveDesktop as distinct hosts.
2. **Provider.** Match the job kind and required model to the table below. Apply read independence using the
   author's run and file identity. A required producer, judge or game role stays bound as the pipeline says.
   A Codex job with a later Sonnet step records that dependency. A valid Codex result can wait for a lander.
   The landing queue takes its normal lane priority when Claude room returns.
3. **Account.** Use the live account on the target Claude host, if the account plan gate permits it. A spare
   account elsewhere is a future choice until the plan makes it live on a supported host. Use the approved
   Codex sign-in and the verified Work Desktop Gemini sign-in. The account ID names a quota pool. Two hosts
   using one pool share one row and one admission total. A provider with several pools has room if any permitted
   pool can take this work. Each provider gate also applies any shorter window or model pool it enforces.

Visit ready offers in existing priority order, then by ready time and stable ID. Each lane supplies its
current order. If two lanes share a route, merge their ready heads by ready time at the same priority.
Respect an explicit owner placement that passes the gates. Otherwise prefer Codex on jobs in its current lane.
A full Codex queue waits when the old lane owns the item. A Codex attempt that the lane returns can use
Claude or another qualified provider. For other choices, prefer an account with measurable allowance at risk.
Reuse the account plan's Burn Mode signal where it applies. Compare the earliest reset among these accounts.
Use the lane's existing provider and host order for ties, then stable IDs. A percentage point on one account
does not measure the same work on another. A missing burn rate gives no rank bonus. It does not close a
fresh, open gate. Record a wait when every usable triple is blocked.

Recheck the source revision, hold, need for the work, room and account gate at pickup. Machine choice can change
for a new attempt. A continuation keeps its session, account and host rules. The router never orders a Claude
switch to improve its score. The account plan still owns its save and emergency orders.

## Allowance by account and by day

A **leave line** is the share that the plan protects. **Room now** is the measured remainder above that line,
subject to all other gates. A **daily allowance** is the room the policy permits during a Pacific calendar day.
The first version shows the permitted intervals up to and after each line change or reset. It keeps the weekly
pool as the binding allowance. It does not add a fresh slice at midnight. The owner previously ended the rough
daily split and the evening reserve. Confirm any new hard daily split before adding one.

| Account alias | What sets the allowance | What the router reads |
| --- | --- | --- |
| Claude `system` and `lukas` | The account plan's active step, holds and exceptions. In the flat reset-day rule, the plan uses the Claude floor. | The account plan's measured rows and effective line. Also read its drain decision and each host's live account and notice. |
| Claude `steven` | The shared account's own step and reserve schedule. The owner set 30% reserved Monday, 20% Tuesday morning and 10% Wednesday morning. The recorded Dec 1 change permits 20% until Wed 06:00 Pacific, then 10% until reset. | Read the accepted revision and exact times from the plan. The schedule opens room. The account plan decides when to switch. |
| Codex `codex` | Its plan step and any active schedule. The flat reset-day rule allows the meter line to reach zero. A schedule supplies its own line. | Read `codex_advice` and the plan's meter. Verify the provider's own gate at pickup. The seed is for fixtures. Use the accepted current revision for live routes. |
| Gemini Work Desktop | The verified sign-in's provider windows and any reserve that the owner sets. Provider identity, reset, reserve and available room are UNMEASURED for this route in this clone. | A local worker reports the measured pool, windows and reset, with sample time and source. The `jpl-genai` status reader is a lead. Confirm that it reads the same pool as the Work Desktop before using it. |

The owner or authorized Conductor sets the account plan through `./acct`. Read `line_of_step` through the plan
reader for each time segment. Read the active revision, including temporary steps and the reason for any fallback
revision. The router changes no account order or reserve. An authorized configuration change sets any Gemini
reserve and pilot permission. It records the actor, reason, effective time and prior value. With no approved
Gemini reserve rule or fresh meter, automated quota routing to Gemini waits. The current outside review can
continue under its existing authority until its job kind moves to the router. A named pilot may use a single
approved offer while the meter is UNMEASURED. The provider still decides whether it can start.

The [owner's Dec 1 ruling](../../../conversations/2026-12-01-1531-d30db942.md) names the weekday reserves.
The [plan handoff](../../../conversations/2026-12-01-1733-e7b0c017.md) records the dated steps.
See the [account plan boundary](../2026-11-24-account-plan-one-file/boundary.md) and the
[schedule boundary](../2026-11-27-account-line-schedule/boundary.md) for the decision rules.

Store timestamps in UTC and display them in Pacific time. For today, start from the latest valid sample. Split
the day at effective line changes, provider window resets and any timed holds. In each window, show the leave
line and the fresh room now. A future interval shows its policy and any forecast with its basis. Show
`await fresh meter` after a reset until that window has a reading. Tomorrow uses the same method. Carry the same
unspent allowance through midnight. Never add two rows for one pool or count the same headroom twice when a line
falls. A later interval can reuse what a prior interval leaves. Show the provider's day as its account rows and
the count that can take work. Sum measured spend in weighted tokens. Each total states which rows have spend
measurements. Do not sum percentages or infer a weighted-token allowance from them.

If the owner asks for hard daily slices, add one rule to the budget policy for each pool. Its fields give the
daily amount, unit, carry rule and reset-day exception. The adapter must prove that usage and reservations
match the unit before the slice can bind. Apply the weekly gate as well as the daily gate.

Use `role_launch.MODEL_PRICES` for `weighted_v2`. Weight uncached input, both cache write periods, cache reads
and output for each model in the usage record. One uncached Opus 5.5 input token has weight one. Convert supported
older records with `tokens_v2`. Copy remote measured spend with its unit and source. Keep unpriced usage or
missing classes UNMEASURED. Codex has usage records and a quota meter, but no weight row in that table. Gemini has
no weight row either. Display their verified provider quota as a percentage when one exists. Every displayed
spend value uses weighted tokens.

Charge actual work to its named pool once per usage receipt. Count spend from failed work against the account
when measured. The pipeline still decides what counts toward a stage ceiling. Keep outstanding reservations
once per attempt. In a pool with a proved job estimate in its gate's unit, subtract pending demand before
admission. Count only the part of an active reservation that the latest reading does not already include.
An adapter with no validated estimate uses its existing admission and concurrency safeguards. Show the
remaining exposure as UNMEASURED. Keep existing parallel starts within those safeguards. A meter is not a
promise that owner use or running jobs will leave enough room. Recheck just before launch. Preserve an
existing external run stop, including at a handoff. Keep spend, limits and router traces out of agent briefs
and tool outputs. The account plan owns its existing emergency warning exception.

## Work each provider can take

| Provider | Initial work | Evidence and next step |
| --- | --- | --- |
| Codex | A non-mod offline Workshop ticket with a failing selftest or acceptance check. Also a blind review of new machinery with the review check. | The lane proves a build by its check and a Sonnet recheck. It uses a consult receipt for review and a separate Sonnet judge. The recorded review calibration called both agreed faults Problems and none of eight agreed polish claims Problems. It matched 33 of 35 labels. Build success across kinds and weighted spend are UNMEASURED here. |
| Claude | Current Workshop work, fresh reads, landers, fixes, Maturation roles and live roles as their rules allow. Keep the required role model, maker and judge split, and session pin. | One Opus 5.5 code-fix judgement used 65k to 70k weighted tokens from a prepared fork and 208k from cold. This is one case. It supplies no fleet-wide estimate. Quality and spend for other work without a comparable measurement are UNMEASURED. |
| Gemini | Start with fresh reads on the Work Desktop. Add blind reviews of new machinery as a checked pilot. Then pilot the rulings digest and the read-only XML def audit defined in the role. | The Dec 1 log records completed fresh reads. The 01:22 entry reports a test with 16 checks and a planted fault. Eight outside review branches needed hand landing on Nov 30. These are run and handoff evidence. Review error rate, digest quality, audit quality, turnaround distribution and weighted spend are UNMEASURED. |

Use the existing fresh-reader check and hold back earlier findings from a blind reader. For new machinery,
try the existing review calibration cases and the actual return path before routine sends. For the digest,
run a checked sample of BARE rows against their source and proposed homes. A Conductor accepts each proposal.
For XML audits, use known fault fixtures with clean and faulty definitions. Keep the changes read-only.
Record pass, findings, platform gaps, review wait and return time. Agent work that changes code or tests still
goes through the existing proof and landing steps. A model's success on one kind gives no permission for
live games, broad edits or another kind.

The [Codex calibration boundary](../2026-11-26-code-review-calibration/boundary.md) gives the pass rule.
The [recorded Codex reading](../../../conversations/2026-11-26-0445-01e3b781.md) gives its score.
The [Opus measurements](../2026-12-01-stages-are-report-cards/fork_readings.json) give usage for each call.
See the [outside reviewer log](../../../infrastructure/agents/outside_reviewer_log.md) and the
[outside review lander boundary](../2026-11-30-outside-review-lander/boundary.md) for the Gemini handoff evidence.

## Gemini round trip

Use the private repo as mail. Archmagi cannot reach the Work Desktop directly today. Use a local worker
on the Work Desktop that pulls a separate router exchange ref. It also pushes a worker-owned receipt ref.
Leave review branches to the existing lander. Use the existing private repo access on each machine.
The model sees the work brief and its assigned tree. The worker handles meter, claims and receipts.

1. Archmagi reserves the item and makes an offer with a route ID, attempt ID, pinned source revision and job
   kind. It includes the role brief, permitted files, expected result and check. The offer carries no spend
   or provider credentials. The local worker checks its sign-in, room, tools and source revision. It sends
   a heartbeat and structured meter sample or an explicit UNMEASURED reading. It replies ready or refused.
2. The router rechecks the offer and writes a grant for that attempt. The worker starts only after it fetches
   the grant and rechecks its own gates. It records pickup and starts Gemini under a supervisor with a stable
   attempt ID. The supervisor records whether that attempt started. A worker restart looks up that attempt
   and replays its receipts without starting it twice. If proof is missing, reconcile before another grant.
3. The worker sends the route and attempt IDs, base and result revisions, and verdict or refusal.
   It adds check evidence and measured usage when available. It stages the artifact on a per-attempt ref
   outside the lander's scan. A retry returns the same receipt. The router verifies the sender, IDs, base,
   result revision and permitted paths. A result for an old attempt stays in history.
4. After validation, hand the pinned review result to the existing `outside-review/<TICKET ID>` path.
   Give the Conductor the pinned audit or digest report. The Archmagi lander handles records-only branches.
   Code or test changes wait for the Conductor's judgement and proof on Archmagi. A result held for review
   keeps the item claimed. The existing ticket check decides closure after landing. Report that outcome
   back once. A platform-only failure is evidence about the worker. It gives no finding against the code.

For a grant sent but still unclaimed, request cancellation and wait for the worker's proof that it never
started. The worker uses the same local record for consuming a grant and accepting a cancellation.
Use the next successful sync to settle which won. A heartbeat gap alone gives no right to issue another grant.
Show the last contact and the owner of the next move. A human can reconcile the worker and recover a lost receipt.

## Claims, apply and failure

The planner reads facts and returns decisions. A dry or shadow pass never takes a claim, probes, sends or lands.
One apply loop owns the durable route journal. Each decision records the offer and policy revisions, candidate
reasons, sample times, attempt and receipt IDs. Record a claim and its pending send together before launch.
The launch door uses the same attempt key on retry. If its acknowledgement is lost, look up the prepared job or
unit by that key. A route moves through offered, claimed, sent, running, result held and done. It can also end
as declined, cancelled or failed. Keep the claim until a terminal receipt, proof of no start, or an accepted
result handed to the next step. A late result can never turn a failure into a second landing.

The claim is by item across machines and providers, with all bundle members claimed together. Reuse the
start-check and detached item lock for local and SteveDesktop starts. Wire manual starts and bundle starts
into the claim read before adopting their work kinds. A host's own independent start needs that same authority
before it can work a routed item. The existing remote lock alone only sees starts it knows about.
Keep a durable receipt for every handoff. With an unknown run or unknown dispatch ACK, wait and reconcile.
There is one apply owner per work kind. Rollback stops new grants, reconciles all claims, then returns offers
to the existing lane. A process restart restores claims before reading new offers.

| Event | Router act and page reason |
| --- | --- |
| Meter stale, missing or from the prior window | Show age and cause. Ask the existing Codex refresh path on an applied pass for a refreshable stale reading, even without ready work. Recheck after the probe. Read the next Claude notice or ask the Gemini worker for a fresh local sample. Try another eligible triple when the item has no live claim. |
| Account at its leave line, draining, or quota refused | Stop new admissions to that pool. Let the account plan and launcher handle their current runs. Try another live, permitted pool or provider for unclaimed work. Otherwise show the known reset or next gate event. A successful new reading opens the route again. |
| Machine down, too full or unknown | Before send, omit that host and try another permitted triple. After send, keep the claim until the launch status is known. A hung remote read cannot prove that a run is gone. A game or session waits on its pinned host. |
| Provider refuses | A quota refusal waits for a new window or gate reading. A form refusal gives the named repair. Retry only after the request changes. A transport fault uses the door's existing recovery and absence proof. A content or permission refusal waits for review. A temporary capacity refusal can use another permitted route once the first door proves no start. A failed work check follows the pipeline's existing retry rule. |
| Work changes while a result waits | Keep the artifact and old receipt. Recheck the hold, source revision and current outcome check. The normal lander accepts only a result for work that is still due. |

Each new bound must name its danger and evidence by the number. Reuse the account plan's notice age since
a stopped timer can leave an old HOLD. Reuse the Codex probe spacing since reading the meter can itself use
allowance. Reuse machine brakes since a lander and build can overload a host. For the Work Desktop, derive
heartbeat age and recovery timing from observed sync and offline gaps during a pilot. A timeout alone
never frees a claim. Start with the existing review role's serial pickup rule. A second claimant could read
or change the same ticket. Expand after the worker can prove distinct claims and the host can show room.

## The small page

Generate one private page from one snapshot. List accounts vertically and time across the page. Each day shows
its allowed intervals and measured spend when available. The first view shows today, tomorrow, the next reset,
current waits and recent routes. A link opens the rest of the local decision history. Show stale input age even
if the page itself is fresh. The page has no launch or account controls. A bad snapshot keeps the prior page
with its old time and a stale mark.

The figures below are fixture values. Percentages describe quota room and protected reserves.

```text
WORK ROUTER   Tue 01 Dec 09:30 Pacific   sample view

Account           Tue allowance                 Wed allowance                 Next reset
Claude system     0 pts now at 5% line          Re-read at reset               Wed 12:00
Claude lukas      0 pts now at 1% line          1% line                         Wed 15:00
Claude steven     19 pts above 20% reserve      20% to 06:00, then 10%          Wed 13:59
Codex             56 pts above 0% to reset     Plan line applies               Tue 13:36
Gemini desktop    UNMEASURED                    UNMEASURED                      UNMEASURED

Measured spend today: Claude system 2.1M weighted tokens
Other spend in this sample: UNMEASURED

09:28  CHECK-A  Archmagi / Codex / codex             Sent. Test fails. Codex has first call.
09:29  FIX-B    SteveDesktop / Claude / steven       Sent. Offline tools fit. Host gate open.
09:30  READ-C   Work Desktop / Gemini / desktop     Wait. Meter missing. Worker contacted.
09:30  LAND-A   Archmagi / Claude / system           Wait. At line. Check again on a plan change.
```

## Offline simulation

**Yes.** Run the real planner against a fake clock, fixture offers, fake launchers and a local bare repo for mail.
Replay account plan history and the ops_watch meter series with the revisions and readings in time order.
Add ticket arrival, readiness, check, host and run facts where captured. Mark gaps. Build an explicit fixture for
the Dec 1 stale Codex incident and repeat it with the current lane as the baseline. Include a scheduled Steven
change that grants room without causing a switch. Test concurrent claims, lost acknowledgements and a reset
during pickup. A replay performs zero live calls and writes only in its test directory.

Count expired room by pool, minutes with eligible work waiting, routes by kind, reserve breaches and duplicate
launches. Track waits caused by a lander. Use recorded meter changes for what happened. Mark any model of
changed burn, runtime or outcomes as a simulation assumption. Missing historical arrivals or Gemini readings
make the related gain UNMEASURED. Replay proves the decision and recovery rules. A live canary proves the
connection and the returned result.

## Build order for Codex

Each ticket has a named acceptance test. Start in fixture mode.

1. **Read the policy and meters.** Export plan revision, effective lines, host login, pool ID, sample age and
   gate verdict. `daily_allowance_keeps_reserves_across_midnight_and_reset` checks Steve's intervals, Codex's
   schedule, shared-pool identity and the need for a new sample after reset.
2. **Plan Workshop routes.** Use actual offer shapes and Codex eligibility. Store one reason per candidate.
   `codex_first_call_keeps_blocks_and_uses_both_claude_hosts` checks ample Claude room, a full Codex lane, a
   changed live login, a blocked ticket and a pinned job.
3. **Replay and compare.** Run the captured week where data exists and the Dec 1 fixture.
   `dec1_replay_refreshes_codex_without_ready_work` supplies a fake refresh in apply and proves that shadow
   makes no call. It checks that Steven's new room changes no live login.
4. **Draw the page.** Emit a versioned snapshot and a local text or Markdown render.
   `page_shows_daily_room_route_reason_and_unknown_spend` checks both days, receipt reasons, stale age, shared
   pools, forecast labels and missing weights.
5. **Make the claim and return store.** Wire the shared read for manual, automatic and bundle starts.
   `lost_ack_and_restart_keep_one_item_run` races host and provider attempts, a bundle member and a repeated
   receipt. A dry pass leaves the store and launch doors alone.
6. **Wrap the existing Workshop launch paths.** Enable a checked slice after shadow comparison. Preserve
   Codex's work and Sonnet's lander. `workshop_launch_and_landing_keep_their_checks` covers both Claude hosts,
   Codex check failure, Claude at line, a parked result and rollback with a live run.
7. **Build the Gemini exchange and meter reader.** Use a local bare repo first. Then do a single known fresh
   read on the Work Desktop. `gemini_returns_one_checked_receipt_after_disconnect` proves that vanished
   heartbeat, lost grant ACK, duplicate mail and a moved branch cause no extra run or landing.
8. **Add Gemini work kinds one at a time.** Use the review cases, digest sample and XML fixtures.
   `gemini_work_kinds_keep_their_checks_and_landing_authority` checks each job and a platform-only failure.
   Turn on quota-based sends when the verified local meter and policy supply a usable gate.
9. **Adopt allowed Maturation placements.** Use its existing stage and host decisions.
   `maturation_routes_offline_and_keeps_game_and_session_pins` checks a busy Archmagi, a full SteveDesktop,
   a missing tool, a live game and a session resume.
10. **Connect the Augur view.** Feed the same read-only snapshot to Augur after its maintainer agrees the
    interface. `augur_shows_one_router_view_from_a_versioned_snapshot` uses a fixture and checks stale input
    and an unsupported schema.

## Scope limits

The router does not buy allowance, change logins, set account lines by itself, clear a hold or move a live
session. It does not take game, bridge, stage or review authority from the pipelines. It does not widen who
can publish or see spend. It does not promise to use every last point. Eligible work, proof of room and
a usable route must meet before reset. Other projects and interactive use may consume the same pool.
The first version measures that shared effect where the meter sees it. Routing those projects is later work.
