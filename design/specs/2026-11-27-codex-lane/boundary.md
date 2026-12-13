# The Codex lane: test-proven list tickets go to Codex whenever Codex has room

Item `RIMMANDRAKE_BUILD_CODEX_LANE_WHEN_CLAUDE_ROOM_IS_SHORT` (promised to the owner on the account-room card of
2026-11-26; launched by `RIMMANDRAKE_ROUTE_REVIEWS_PROVEN_TICKETS_TO_CODEX_ROOM_SHORT`).

Code: `src/RimMandrake/rimflow/codex_lane.py`, a step of `src/RimMandrake/rimflow/list_dispatch.py` (its tick);
`src/RimMandrake/rimflow/codex_starters.py` (the census of the starters of Codex work).

Settings: the `codex_lane` block of `src/RimMandrake/rimflow/list_dispatch.json`. Tests:
`src/RimMandrake/rimflow/selftest_codex_lane.py`.

## What it does

Explicit Codex orders with unfinished checks use the whole-item repair in
`design/specs/2026-12-03-codex-order-waits-moves/boundary.md`.

Whenever Codex has room (its own leave line in the account plan), each tick of the ticket lane takes the
test-proven tickets of
`list_home.py offer` out of the Claude lane and sends each one to Codex, in its own scratch clone. When Codex ends,
the Codex work unit runs the ticket's own check in that clone. Only a result whose check holds goes on: one Sonnet
run (a test proves the code) applies the diff in its own clone, runs the check again, judges each Problem in the diff
by the significance rule of `src/RimMandrake/rimflow/roles/code_review.md`, and lands with `./publish`. A result whose
check fails is not landed; the ticket goes back to the Claude lane. A blind review ticket of new machinery (check
`new_machinery_review.py holds`) goes by the review route instead: Codex reads its files and their pages by
`roles/code_review.md` (one `gpt_consult`, no clone), and one Sonnet judge records each clean read by the consult's
receipt (`code_review_status.py mark-clean --gpt-job`), fixes each Problem test first, publishes the records and
closes the ticket when its check holds. The same door sends a code review by hand (`codex_lane.py review
<path>...`): Codex returns the findings, one Sonnet run judges and fixes.

The Codex door is Dispatch's (`src/RimMandrake/Utils/agent_runner.py` for a build in a clone, which edits files;
`src/RimMandrake/Utils/gpt_consult.py` for a review, which reads inlined files). Both pass the account plan's gate
first (`src/RimMandrake/Utils/codex_advice.py`).

Offline simulation: yes. The selftest drives the real `plan`, `execute` and `work` functions with a fake notice, a
fake Codex meter, a fake Codex runner, a fake check and a fake launcher.

## ACCEPTS

- A tick of `list_dispatch.py` with its facts (`gather`): the open list items with their outcome check, its verdict,
  their mod reading, their block, wait and lease.
- The account plan's notice (`account_plan.notice_dir()/notice.json`), on the deciding machine or on a following one.
- The Codex advice of `codex_advice.advice()`.
- `codex_lane.py work <ID>`, started by the lane as a systemd unit of family `codex_lane`.
- `codex_lane.py review <path>...` from a seat or the Conductor.

## DOES NOT SURVIVE

- A Codex work unit killed after its result is written and before its own free: the clone stays for the pool reaper.
  A unit killed before its result is no longer here: see the promise **a killed units clone is freed**.
- Two ticks in the same instant: `list_dispatch.py tick` holds its own lock, so this does not happen in ordinary use.
- A Sonnet lander that dies: its own detached-helper record and the left-open route carry it.
- **a-job-file-that-cannot-be-read.** A job folder's `result.json` or `clone` file that exists but cannot be read or
  parsed. `result.json` is written whole (`os.replace`), so only a disk or permission fault reaches it. `result_of` then
  reads no result: a sent try waits, and a dead unit's try is recorded as ended with no result, never landed. The
  land step takes the record's own kind, set at send. An empty or unreadable `clone` file (a kill between its open and
  its write) frees no clone; the pool alarm (`disk.pool_breach`) then names the stranded `cx-` clone.

## PROMISES

- **room short sends a proven ticket to codex**: when the notice is fresh and reads the Claude room short (no account
  can take over, the fleet is stopped, or the live account is at its line) and Codex has room, a ticket that the lane
  offers, whose check fails now and runs a selftest or an `_accept.py`, is sent to Codex, and the Claude lane does not
  launch it.
- **a member of a live bundle or run is never sent**: a ticket that is a member of a live work bundle, or that a live
  run works, is not sent to Codex; nor is any ticket while the run records could not be read. The Claude lane's own row
  for it says which (`in_bundle`, `live`, `blind`).
- **a fresh reader ticket stays with the claude lane**: a ticket that reads a fix (`fresh_reader.is_reader`) uses an independent Gemini read when it has room. Otherwise the Claude lane keeps the ticket under its review pause.
- **codex room sends whatever the claude room**: when Codex has room, a ticket that the lane offers is sent to Codex
  whatever the Claude room reads: ample, short, or a notice that is missing, stale or blind (could not look). The
  Claude room is said on the lane's `codex_send` row and decides nothing. His order by card, about 9:24 AM PST
  2026-12-01: "For CODEX, BURN BABY BURN! We should have been using it harder. Let's eat it up! Max priority!"
  (item `RIMMANDRAKE_BURN_CODEX_LANE_FULL_RATE_IT_SAT_IDLE_SEVEN_HOURS`). Codex's own leave line and the account
  plan's reset-day rule still decide (`his codex share is left`).
- **a mod ticket is never sent**: a ticket that is one mod's work (`mod_work`, a `mod:` home or a mod folder in its
  title), or whose mod reading could not be made, is never sent to Codex.
- **a parked ticket is never sent**: a ticket that is parked is never sent to Codex. Parked means a block that holds
  (`priority.block_holds`), whether its blocker is still open (the tick's `waits_on`) or not (`blocked`), or a dated
  wait still ahead. Failure that happened, 2026-11-30 2:01 AM PST: two tickets blocked on an open item went to Codex,
  because the lane read only `blocked`, and the tick writes `blocked` false when the blocker is open
  (`list_dispatch.block_facts`); item `RIMMANDRAKE_FILE_TICKET_WITH_ITS_BLOCK_LANE_TOOK_THREE_EARLY`.
- **a parked ticket's result is not landed**: a built result whose ticket is parked at the tick (a block or a dated
  wait that came after the send) launches no lander. The result stays `built`, and the first tick that reads the
  ticket unparked launches its lander.
- **a result that fails its check is not landed**: a Codex result whose check does not hold in its scratch clone
  launches no lander and lands nothing; the item gets a note and goes back to the Claude lane.
- **his codex share is left**: when Codex is at or under its leave line in the account plan (his share of the Codex
  week), or the advice could not look, no job goes to Codex, for a build and for a review.
- **a stale codex reading is probed at the next tick**: Codex writes its weekly reading only in the rollout of a call,
  so with no call the reading ages into an ESTIMATE and the advice could not look. When the advice is blind only
  because the reading is an ESTIMATE (`account_plan.can_use`: `reads ESTIMATE`) and the meter reads stale, the first
  applied tick that sees it sends one probe (`agent_runner.codex_probe`, a one-word `gpt_consult` call), reads the
  advice again and acts on that answer, whatever the Claude room reads and whether or not a ticket is ready. No probe
  goes on a dry tick, for a blindness that a call cannot cure (no plan file, a broken reader), or within
  `PROBE_SPACING_S` of the last probe. Failures that happened: 2026-11-30, a 9.2 h old reading held 36 tickets until one
  hand `gpt_consult` call (item `RIMMANDRAKE_REFRESH_CODEX_READING_WHEN_STALE_LANE_SENT_NOTHING_NINE_HOURS`); 2026-12-01,
  the probe waited for a ready ticket, none was ready, and the reading stayed stale from 1:54 to 9:40 AM PST with no
  probe sent (item `RIMMANDRAKE_BURN_CODEX_LANE_FULL_RATE_IT_SAT_IDLE_SEVEN_HOURS`).
- **a passing result gets one sonnet lander**: a result whose check holds launches one Sonnet lander, whose brief
  names the patch, the check and `roles/code_review.md`.
- **one try per ticket**: a ticket gets at most one Codex try; a try that a system failure ended (its unit gone
  before it wrote a result) is voided and does not count; at most `max_live` Codex units live at once, and a ticket
  past them waits for a Codex slot.
- **two failed launches return the ticket to claude**: a ticket whose Codex launch is refused twice in a row (the
  state `void_seen` included) is `stopped` at `max_voids_per_item` and goes to the Claude lane; no tick sends it again.
- **the codex child reads no real state**: the Codex child runs with the Maturation and Dispatcher state paths
  pinned to a sandbox folder of its job (lesson of 2026-11-17: a Codex builder reached the real Dispatcher state).
- **a job that names its sandbox gets it**: `run_codex` runs Codex under `workspace-write` unless its caller names
  another sandbox. A Conductor's Codex job folder (`run_codex_job.py` on Archmagi) may hold `sandbox.txt` with one of
  `read-only`, `workspace-write`, `danger-full-access` (`job_sandbox`); an unknown name raises and names the three.
  The lane's own tickets write no `sandbox.txt` and stay `workspace-write`. Failure that happened, 2026-12-01: the
  droid calibration jobs (item `RIMMANDRAKE_CALIBRATE_DROID_WAVEFORMS_TO_REAL_SAMPLES_FIRST`) could not reach the
  GPU (`GPU access blocked by the operating system`; a plain Archmagi shell lists `/dev/dxg`), so the diffusion
  generator that he asked Codex to drive was not driven.
- **the scratch clone is freed when the patch is saved**: when a work unit ends (built, failed or void), it deletes
  its `cx-` scratch clone; the patch and the answer stay in the job folder. A path that is no `cx-` clone with a
  `.git` is never deleted.
- **the lane starts nothing over the machine line**: while the machine's load is at or over its line
  (`list_dispatch.machine_load`: the larger of the 1 and 5 minute load averages against `machine_load_per_core` times
  the cores, the Claude lane's own gate), the lane starts no Codex unit and no lander. Its tickets stay the lane's and
  wait (`codex_waits`, `codex_built`), with the load on the row. A load that cannot be read is said on the row
  (`load_could_not_look`) and the lane goes on. Item `RIMMANDRAKE_PACE_PUBLISH_CHECKS_BY_MACHINE_LOAD_READ_37`: on
  Archmagi at 2:14 AM PST 2026-11-30, load 36.8 on 14 cores with 8 runs in flight, the lane read no load, and the
  Conductor switched `family:codex_lane` off by hand.
- **a killed units clone is freed**: a work unit writes its clone's path in its job folder (`clone`) as soon as the
  clone exists. When a tick reads a unit gone with no result and voids the try, it saves the clone's changes as
  `patch.diff` in the job folder (unless a patch is there) and deletes the `cx-` clone; a dry tick deletes nothing.
  Failure that happened, 2026-11-30: the Conductor stopped a Codex unit by hand at 2:30 AM PST; its clone stayed
  with Codex's half-made change, and one idle hour later the pool alarm rang on it as stranded work
  (`OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL`). Acceptance:
  `design/specs/2026-11-27-codex-lane/acceptance/killed_unit_clone_freed_accept.py`.
- **review goes by code review brief**: a review job inlines `roles/code_review.md`, each named file and its boundary
  page, and launches one Sonnet judge on the answer. The judge marks each clean file by the job id that
  `gpt_consult`'s receipt names (`[consult] receipt job <id>`); an answer with no receipt id launches no judge.
- **a codex review of new machinery ends in a landed result**: a blind review ticket of new machinery (its title and
  its `new_machinery_review.py holds` check) is sent to Codex as a review, though its check runs no selftest. Its
  work unit makes no clone: one `gpt_consult` reads the files by `roles/code_review.md`, with what each needs to be
  judged (`review_files`): a page brings the code its Code: line names and its tests file; a code file brings its
  pages and their tests. The judge marks no file that Codex says it could not judge. An answer
  with its receipt id is `built`; its Sonnet judge's brief marks each clean file by that id, publishes the review
  record shard, files the fresh reader of each fix, and closes the ticket when its check holds. An answer with no
  receipt id is void. A review ticket whose one try went by the build route (`failed`) gets one review try; a failed
  review try is final. His code review pause (`list_dispatch.json` `code_review_pause`, his card of 2026-11-29
  'Pause until the reset', so that the Claude account lasts) holds the Sonnet judge, which spends Claude: the result
  stays `built` (`codex_built`, the pause on the row) until the pause lifts. The Codex read spends no Claude and goes
  under the pause, and the tick's facts run its check under the pause (`list_dispatch.runs_check`; on 2026-12-01 the
  tick ran no check for an `off` ticket, so 23 such tickets read no failing check and the lane sent nothing). Any
  other switch (a game pause, a family off) sends nothing and runs no check. Failure that happened, 2026-11-30 and 2026-12-01: six such tickets went to Codex as builds and
  ended `failed` (DIRTY ... never marked clean), since no build writes a review record (item
  `RIMMANDRAKE_BURN_CODEX_LANE_FULL_RATE_IT_SAT_IDLE_SEVEN_HOURS`).
- **the lane sends at the burn rate**: the shipped settings send `max_live` builds and `max_live_reviews` reviews in
  one tick (6 and 6); a ticket past its kind's slots waits for a slot (`codex_waits`) and does not go to Claude.

- **every codex unit carries the machine settings**: `launch_work` passes each `detached_helper.MACHINE_ENV` variable
  that its own environment sets (`machine_setenv`) into every work unit, a lane or host job as well as a whole job. So a
  `./publish` inside a Codex job keeps the machine's one kept check tree (`RM_TREECHECK_SLOTS=1`,
  `PUBLISH_TEXT_IN_SLOT=1` on SteveDesktop). Measured 2026-12-02: the `rm-codex-host-*` units there ran with an empty
  Environment, and the kept check trees held 11 GB, two trees, on a work disk under its pool floor.
- **a whole runs clone returns with its work saved**: when a whole run ends, its work unit hands its `cx-` clone to
  `job_clone_return.return_clone` before it writes `result.json`. Every commit no remote has and every changed,
  untracked or ignored file go to a bundle in the run store, and then the clone is deleted. A live process, a job unit,
  a Git operation or a failed save keeps the clone for the pool reaper. `result.json` holds the receipt
  (`clone_return`: freed or kept, the reason, the bundle). A return that fails in any other way also keeps the clone,
  and the result is still written. Failure that happened, 2026-12-03: five ended whole jobs on SteveDesktop kept 13.5 GB
  of cx- clones for the reaper's 24 h, one of them with no work in it, and the pool's room check read SHORT
  (`LIVE_RESTORE_RM_POOL_ROOM`).

## LIFE CYCLES

One record per ticket in `<list_dispatch state dir>/codex_lane/state.json`:

- (none) -> `sent`: the tick launched its Codex work unit.
- `sent` -> `built`: Codex ended and the check holds in the clone.
- `sent` -> `failed`: Codex ended with no answer, an empty diff, or a check that does not hold. Final: the ticket
  goes back to the Claude lane. One exception: a review ticket whose failed try went by the build route (its record
  has no `kind: review`) gets one review try.
- `sent` -> `void`: the unit is gone with no result (its clone is freed by that tick), or Codex gave no answer, or the
  gate refused. The next tick may
  send it again (`void_seen`); after `max_voids_per_item` system failures in a row it is `stopped`, and the Claude lane
  takes it.
- `built` -> `landing`: the Sonnet lander was launched. A ticket that is parked at the tick leaves it `built`. A refused launch leaves it `built` for the next tick whose
  account gate goes.
- `built` -> `gone`: the ticket is no longer open with a failing check (closed or fixed by another route), so no
  lander starts. Final: the lane never sends it again.
- `landing` is final for this lane: the lander's own record, its note and its close carry the ticket.

## LIMITS

- `max_live` (6): Codex build units live at once. Danger: each unit holds a scratch clone of the shared pool of 16
  (root `CLAUDE.md` §Git) and a check run on the machine; evidence: the pool and the load gate refused launches on
  2026-11-23 and 2026-11-24 (`list_dispatch.json` `_machine_load_per_core_doc`). 6 leaves 10 clones to other writers,
  and the machine load line still holds every unit and lander. Ends no work: the rest wait for a later tick.
- `max_live_reviews` (6): Codex review units live at once (one `gpt_consult` each, no clone). Danger: Codex calls and
  their Python at once on the machine, held by the same load line. Why 6 and 6: Burn Mode read 13.8 points an hour to
  use the Codex week before its reset (9:35 AM PST 2026-12-01); measured build jobs ran 2 to 15 min and moved the week
  reading by about 1 point each, so the lane needs about a dozen jobs live; at 2 it could not.
- One Codex try per ticket, by the life cycle (`failed` is final). Danger: a chain that feeds itself, the retired loop
  of 2026-11-05 (`list_dispatch.json` `_max_runs_per_item_doc`). Ends no work: the Claude lane takes the ticket.
- `max_voids_per_item` (2): system failures in a row before the lane stops trying a ticket (`stopped`). Danger: a launch
  sent again every tick into the same failure (root `CLAUDE.md` §A fault of form: a program never sends the same
  refused input again unchanged; as `max_never_started`). Ends no work: the Claude lane takes the ticket. A refusal at
  his leave line is no strike.
- The Codex call deadline is the door's own hang guard (`agent_runner.run`, 7200 s); a review uses `gpt_consult.py`'s.

## The hand door

`codex_lane.py send <ID> [--brief FILE] [--sandbox MODE]` sends a whole Codex item from
its ledger title and optional brief. It shares the Workshop tick lock and state. A whole
run owns the work through proof and private publication. It records its result and then returns
its own clone: the work no remote has goes to the run store first, and the clone stays only when that is not safe. Gemini work uses the same door with `--provider gemini [--model gemini-ID]`.
The hand door uses the neighboring starter's `provider` field contract.

- **a hand send is visible to the next tick**: a permitted hand send launches one unit and records it in the lane before releasing the tick lock. The next tick reads `codex_live` and sends no second run.
- **a hand send obeys stops orders and claims**: a stopped, parked or leased item, a different provider order, or a duplicate live lane record starts no unit.
- **a whole item owns its proof and landing**: the worker gets the item and brief, can publish them through the repo door, preserves in-progress work, and never produces a patch for a Claude lander.

## A lander's host and patch

Build landers can use a supported offline host with an open Claude gate and room when
Archmagi cannot take them. Codex review judges need the local consult receipt.
A remote lander gets the checked patch through the host's file door and its brief
names the file on that host.

- **a built patch goes to an open claude host**: with Archmagi at its account or load line, a ready patch goes to SteveDesktop when its host gate, capacity and work switch allow it. The brief points at the received patch.
- **a stale patch returns to codex before landing**: check the patch against the current origin/main tree before spending a lander. A conflict returns the item to Codex. An unread source or unavailable transfer leaves it built.

## Work placement

- **codex send goes to stevedesktop over load.** An offline build with a permitted SteveDesktop route goes there at Archmagi's load line. It gets one whole-work packet. The next tick retains the claim while it awaits a host receipt.
- **a whole send the host refused is sent again.** A whole send that its host refused before pickup (`remote_refused`, no unit ran) spends no try and goes back to the send queue. A whole unit that started and then ended with no result stays `whole_returned`, because it may have published part of the work.
- **codex first spills only compatible work.** When the Codex lane is full, an unbound compatible ticket can use a Claude host with room. A binding order or a picture product keeps the ticket waiting for its capable provider.

## Claims at run-now

- **a codex claim holds run now.** A Workshop run-now tick reads the active Codex claim and starts nothing on that item. The detached hand door reads the same claim before launch.

## Gemini fresh reads

- **claude saving review pause admits zero claude steps but honors pipe off.** The code review pause lets an independent Gemini fresh read take a lane slot. An item stop or the game-work pause prevents the read. A Claude judge on a Codex review still waits for the review pause.
- **a gemini hand send keeps its pinned model.** A hand send records the Gemini provider and its model on one whole job. The next tick reads the same live job. A Claude model is refused.

## Gemini slots that free and fill in the right order

Item `RIMMANDRAKE_REPAIR_GEMINI_PATHWAYS_LANE_AND_WORK_DESKTOP`. Readings of 2026-12-08, 3:47 AM to 6:20 AM PST (journal of the
`rm-codex-lane-*` units, the lane state, `infrastructure/state/gemini_worker/claims.jsonl`): Archmagi's 4 Gemini slots
held outside-review reads; the fix ticket `RIMMANDRAKE_FIX_ROUTER_PLAN_READS_WAIT_WHEN_GEMINI_FULL`, ordered to Gemini,
waited from 4:03 AM PST on and no Gemini run took it.

- **a same second send gets its own scratch clone.** `make_clone` names each clone from the ticket id's first 30
  characters, a short hash of the whole id and its job, and the second. Two tickets with the same first 30 characters,
  sent in the same tick, get two names. Failure that happened: from 3:47 AM to 6:20 AM PST on 2026-12-08, the
  `RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_*` reads sent in one tick shared one name; all but one ended `void` ("destination
  path ... already exists"; "git read-tree -mu HEAD: cannot create directory") at each tick, a void spends no try, and
  the next tick sent them again, so the four slots held reads that never ran. Test: `t_same_second_sends_get_own_clone`
  in `selftest_codex_lane.py`.
- **a gemini order the work desktop handed back starts on archmagi.** A ticket ordered to Gemini that has a failing
  check waits for the Work Desktop's marked-ticket pass while that machine reads room. When the worker's last end of
  that ticket in `claims.jsonl` is `handed_back` (it asks for the account plan, the control store, a systemd unit and
  the like, which only Archmagi has), Archmagi's own Gemini takes it when a slot is free, as when the Work Desktop has
  no room. Failure that happened: the Work Desktop handed the router fix back at 4:42 AM PST on 2026-12-08 ("asks for
  the account plan"), and the lane went on leaving it to that machine. Test: `t_desktop_hand_back_starts_on_archmagi`
  in `selftest_gemini_lane.py`.
- **a fix or a build is placed before a review read.** Each tick places the tickets that the lane can send in this
  order: each build or fix, then each review read (a blind review of new machinery, a fresh reader, an outside-review
  read); tickets of one kind keep their order. A read never takes the last free slot while a fix that fits waits in
  the same tick. The same order holds on the router's bound path: `list_dispatch.router_sends` starts the plan's rows
  by `placement_rank`, so a fix takes the last free Gemini slot before a read (router.binds went on at 6:37 AM PST
  2026-12-08). Tests: `t_fix_placed_before_review_read` and `t_bound_sends_place_fix_before_read` in
  `selftest_gemini_lane.py`.
- **a ticket the work desktop handed back is not sent there again.** `desktop_refuses` names the hand-back for a ticket
  whose last end of the Work Desktop worker is `handed_back`, so the lane's `gemini_place` and the router's plan place
  it on Archmagi. Test: `t_desktop_refuses_a_ticket_it_handed_back` in `selftest_gemini_lane.py`.
- **a work desktop send whose folder never reached origin is sent again.** A Work Desktop send whose job folder
  (`infrastructure/agents/gemini_worker/jobs/<attempt>/request.json`) is not on origin/main 30 minutes after the send
  never reached the worker's queue. The tick reads it as refused before pickup: it spends no try, holds no Work Desktop
  slot and goes back to the send queue. Failure that happened: two such sends of 2026-12-07 (attempts
  `RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_6D1A3D592AAB-74bdee53...` and
  `RIMMANDRAKE_DECIDE_HAND_ACT_FOLD_RULE_FOR_CONDUCTOR_MOVES-b4aa2dd9...`) held 2 of the 4 Work Desktop slots for 25
  hours with "awaiting host receipt". Test: `t_desktop_send_with_no_folder_is_sent_again` in
  `selftest_gemini_lane.py`.

## Running Codex jobs stop at the line, and every starter of Codex work asks the line

Item `RIMMANDRAKE_FREEZE_RUNNING_CODEX_JOBS_AT_LINE_EVERY_STARTER_ASKS`. The user, 11:26 AM PST 2026-12-13: "Please do
not allow CODEX to be fully consumed like this when other resources remain. It is valuable to have CODEX remain
available throughout the week." Case: `design/RimMandrake/codex_week_spent_2026-12-12.md`. On 2026-12-12 the line was
read once, when a job started; 17 jobs that were already running spent 84% of what burned after the line, and three
callers (fresh reads, a job's own subagents, a hand thaw loop) never asked.

Code: `codex_lane.hold_at_line` (called by `step()` at each applied tick, before the lane's own early return, so it
runs with the lane switched off too), `codex_lane.codex_units` (the reading of the units), the census
`src/RimMandrake/rimflow/codex_starters.py`. Tests: `selftest_codex_lane.py` (prefix `t_hold_`),
`selftest_codex_starters.py`.

What happens at the line. The tick of `list_dispatch.py` (Archmagi, every 10 min) reads Codex's answer to `./acct
can-use codex` (`codex_advice.advice`, the share of the lane, after its one probe when the reading is stale). At NO
(LINE) it freezes each running Codex unit on both machines (`systemctl --user freeze`, by ssh for SteveDesktop, the call
of `waiting_starts.systemctl`): `rm-codex-job-*`, `rm-codex-host-*`, and each `rm-codex-lane-*` unit whose job folder
does not name Gemini. A frozen job keeps its processes, its clone and its work; it uses no Codex while frozen. The
record of each freeze is written before the call (`codex_lane` state, `line_frozen`), so a crash after the freeze still
leaves a unit that the lane thaws. At OK it thaws each unit of its own record and no other. A blind answer (could not
look) changes nothing: frozen units stay frozen, running units run.

How often it freezes and thaws, on the ramped line of now (`Mon 00:00=88 hold; Sun 08:00=10 ramp`, plan rev 39). The
gate says OK only while the level is over the line (`account_plan.can_use`, `left > line`), and the meter is a whole
percent. The ramp releases 78 points over 152 hours, one point in about 1.95 hours. A frozen fleet spends nothing, so
the level stays and the line falls under it after at most about 2 hours: a thaw. Jobs then spend about 1 point in 5 to
12 minutes (9 to 12 points an hour on 2026-12-12, the case page section 2), and the next tick (10 minutes) freezes
them. So on a ramp the lane freezes and thaws about once in 2 hours, and Codex is spent at the ramp's pace. On a hold
step (`88 hold` until Monday) the line does not move, and a job frozen at it stays frozen until the ramp begins. There
is no pause of its own between a freeze and a thaw. Danger that a pause would guard: a job frozen and thawed many times
an hour, with a Codex call cut each time. Evidence that the rate stays low without one: the whole-percent meter and the
ramp's 1.95 hours a point (above), and the tick's 10 minutes bound it to at most 3 freeze-thaw pairs an hour even on a
reading that flaps. Evidence that a freeze does not lose the job: 12 scan-fix jobs frozen about 2 hours on
2026-12-12 (12:40 PM to 2:37 PM) were thawed and ended their work (case page section 1).

The starters of Codex work, and whether each asks the line:

| starter | asks the line | how |
|---|---|---|
| a Codex lane or whole job (`codex_lane.work`, `run_codex_job.py`) | yes, at its start and at every tick after | `gate()`, `agent_runner.quota_gate`; then `hold_at_line` |
| the subagents that a running whole job starts (`codex exec`, Codex's own agents) | counted with the job | they run in the job's unit (its cgroup), so the freeze stops them with it; the job's rules (`RULES_WHOLE`) tell it to ask `./acct can-use codex` before it starts one |
| a fresh read on Codex, on either machine (`fresh_read_beside.codex_call`) | yes, at each call | `codex_advice.gate`; a NO refuses the call (`CodexAtLine`), and the fresh reader goes to its next provider |
| a thaw by the who-starts-next rule (`waiting_starts.maintain`) | yes, for a Codex unit | at LINE it keeps a Codex unit frozen and keeps its record |
| the hand loop `thaw_scanfix.sh` (SteveDesktop home folder, outside the repo) | yes | it runs `./acct can-use codex` before each thaw |
| `gpt_consult.py`, the lane's review | yes | `codex_advice.gate` |
| a Codex judge (`judge_provider.native_command`), the canon vision check (`canon_check.codex_vision`) | yes, at each call (new) | `codex_advice.gate` |
| a Tweak's Codex reader (`tweak.provider_read`) | yes, at the call (new) and at the pick | `tweak.provider_allowed` (`account_plan.meter_answer`) |
| the picture tools (`facing_regen.gen`, `diagonal_front_back.draw`, two mockup scripts) | no: excused | `codex_image.py`; picture calls do not show on the weekly meter (about 1 Mw of 381 on 2026-12-11 to 12, UNMEASURED), and Codex makes all graphics by the user's reservation of 2026-12-07 (`codex_starters.EXCUSED`) |

The census `python3 src/RimMandrake/rimflow/codex_starters.py census` reads the source of `rimflow/` and `Utils/` and
is red for a function that starts Codex work (an argv of `codex exec`, a call of Dispatch's door `.ask`/`.agent`, an
argv of `codex_image.py`, a thaw of a unit) when no path into it passes the line: the function itself, or every
function that calls it, must reach `account_plan.meter_answer` or `agent_runner.quota_gate` in the call graph of
`work_starters.Graph`. `EXCUSED` names each start that spends no Codex or that a person runs, with its reason; an
entry that makes no start now is red. On the code before this item (`e287db1f58`) it named 5 starts: the fresh read's
`codex_call` (two argv), the Codex judge, the canon vision check and the Tweak's Codex reader. "Asks" is reachability:
a function that calls the gate anywhere asks, whether or not the gate's answer stops the start (DOES NOT SURVIVE of
`work_starters.py`); so each start fixed here asks at the call itself. The art daemon's picture calls (`artpiped` through
`imagecall.call`, an argv held in a variable) are not seen.

- **a running codex job is frozen at the line.** At NO, each running Codex unit of both machines is frozen and recorded;
  a Gemini unit is not. Test: `t_hold_a_running_codex_job_is_frozen_at_the_line`.
- **a job frozen at the line is thawed over it.** At OK, each unit of the record is thawed and leaves the record; a unit
  that is gone leaves it too. Test: `t_hold_a_job_frozen_at_the_line_is_thawed_over_it`.
- **a unit frozen by another is left to it.** A unit that was frozen when the line came (the who-starts-next rule, a
  person) is not recorded, and the thaw at OK does not touch it. Test: `t_hold_a_unit_frozen_by_another_is_left_to_it`.
- **a blind reading freezes and thaws nothing.** Test: `t_hold_a_blind_reading_freezes_and_thaws_nothing`.
- **every codex start asks the line.** The census is green on the tree, and red on a planted start that no path into it
  asks. Tests: `selftest_codex_starters.py`.
- **a codex fresh read asks the line itself.** `fresh_read_beside.codex_call` refuses at NO before it starts `codex
  exec`. Test: `t_a_codex_fresh_read_asks_the_line` in `selftest_fresh_read_beside.py`.
- **a codex unit is not thawed at the line.** `waiting_starts.maintain` keeps a Codex unit that it froze frozen while
  the answer is NO. Test: `t_a_codex_unit_is_not_thawed_at_the_line` in `selftest_codex_lane.py`.

DOES NOT SURVIVE:
- **a-burst-between-two-ticks.** The freeze comes at the next tick, up to 10 minutes (and the tick's own run time) after
  the level met the line: about 1 to 2 points at the burn of 2026-12-12.
- **a-tick-that-does-not-run.** With the Workshop tick stopped, nothing freezes; the start gates still hold.
- **a-job-frozen-past-its-hang-guard.** A whole job frozen longer than the rest of its hang guard (60 h of wall time,
  `job_clone_return.WHOLE_JOB_HANG_S`) ends at its thaw by that guard; its published units stay landed and its clone
  is returned with its work (`finish_job`).
- **a-unit-two-freezers-hold.** A unit that the lane froze at the line and the who-starts-next rule then froze for load
  is thawed by whichever thaws first.
