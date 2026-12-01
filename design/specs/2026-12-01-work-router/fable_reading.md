# Fable 5.2 reading of the work router design (third reader)

Read on 2026-12-01, 11:00 to 11:20 AM PST, on Archmagi. Read whole: `design.md`, `one_page.md`,
`questions_for_readers.md`, `gemini_reading.md`. Code read for the claims below: `rimflow/start_check.py` (whole),
`codex_lane.py` (eligible, plan, launch), `list_dispatch.py` (host_room, host_first, `_decide`, tick),
`detached_helper.py` (item lock, host launch), `control.py` (remote_stop), `Utils/account_plan.py` (reading,
line_of_step, burn_mode, the gates). A line number below is measured in this clone. One inspection, no second pass.

**The finding that orders the build.** No ticket can carry the order "this runs on Codex". No file under `rimflow/`
holds a provider field. The order lived in the ticket's words, so the Claude ticket lane read each of the four tickets
as open work and started Opus on SteveDesktop. The design puts its claims in "a local transactional store outside the
checkout" on Archmagi (design §Purpose and home). A launcher on SteveDesktop cannot read that store. The only record
that both machines read before a start is the ledger: the host launcher runs `./sync` and then asks `start_check.py`,
"the one answer of every launcher". The provider order and the claim go there. This is the pipeline fault that voids
runs today; its test is step 1 of section 3. Codex has `work_router.py`; step 1 touches other files.

## 1. The four questions

1. **Day view: holds, with one sentence to delete.** Falling line: at Wed 06:00 Steven's line goes 20 to 10 and the
   room goes 19 to 29 points; `schedule_at` gives exactly that, so the plan granted it. Midnight: no slice is added.
   Reset with a late reading: `reading()` returns no level once the reset passed, and the design prints
   `await fresh meter`. The wrong sentence is "Two hosts using one pool share one row and one admission total". Case:
   Archmagi and SteveDesktop both live on `steven`, 1 point over the line. Each host admits by its own `max_live`
   (`host_room`, `slot_free`), and a point in runs is UNMEASURED, so no total exists in any unit. Keep "one row";
   state the total as a count of live runs per pool, or delete it. The page prints the plan's gate verdict beside the
   points: under a hold or a drain the points are not room.
2. **Claims: three real holes.** (a) Manual start on SteveDesktop of a ticket that Codex holds on Archmagi: the claim
   store is local to Archmagi, so nothing refuses; two runs on one ticket. (b) A Codex ticket whose try ends twice
   with no result goes to state `stopped`, and "the Claude lane takes it" (`codex_lane.py:306`); for a ticket ordered
   to Codex that is today's fault again. (c) Lost acknowledgement: `_launch_on_host` writes no record when ssh
   returns non-zero after the host started the unit (`detached_helper.py:3063-3067`); the item lock then reads the
   item free, and `control.remote_stop` (`control.py:3155`) finds no host to send a stop to. A stop whose target is
   not a unit never goes over ssh at all. Stale Gemini grant: moot once the Work Desktop exchange is cut.
3. **Codex first call: both cases leave work waiting, by policy.** Built results with no Sonnet room: the binding
   rule is Archmagi's account gate (`codex_lane.py:329`), and the lander starts only on Archmagi (`launch_lander`,
   host `None`). Today `system` is at its line until Wed 12:00 PM PST, so every built result waits about a day while
   `steven` on SteveDesktop has room. Evidence to change it: the count of built results that waited while a Claude
   host gate was open; that count is not zero today. Full Codex lane beside Claude room and a near reset: the binding
   rule is the owner's card of 2026-12-01 ("For CODEX, BURN BABY BURN!"), coded as "the Claude room is said and
   decides nothing" (`codex_lane.py:335`). Tickets past the 6 slots wait and the Claude lane does not see them.
   Evidence to change it: a replay count of Claude points erased at a reset while a ticket read `codex_waits`.
   UNMEASURED today (question 2 of section 5).
4. **Simpler first cut: yes.** No new store, no migration, no second writer. The order and the claim are ledger
   facts. Attempt state stays in the lane's own state, written by the tick that already holds `tick.lock`: that tick
   is the one writer. The router is a decision function that the tick calls, and a snapshot file for the page. An
   Augur writer waits for a second project; Augur gets the snapshot file and nothing else.

## 2. Gemini's findings

- **Right, and the design must change:** Finding 5 (the review pause: design line 49 would stop the Codex and Gemini
  reads that spend no Claude; `codex_lane.review_pause` exists for this). Finding 4 (both holes, confirmed above).
  Finding 3 (only the host launch reads `RM_PICKED_ACCOUNT`: one use, `detached_helper.py:3042`). Finding 1 (the
  account hold at `list_dispatch.py:969` comes before `host_first` at `:1012`). Finding 8 and its §2 and §4: Gemini
  on Archmagi removes the repo exchange from the first build.
- **Disagree, Finding 2 part 1.** `min_left_pct: 5` is a second floor, not the gate. The host's own gate reads the
  notice, and `machine_notice` computes that notice from the plan's `decide` for that account, with the plan's line.
  The exposure is one timer pass, and the launch asks again. Not significant. Delete the floor (section 4).
- **Disagree, Finding 7 part 1.** Serializing Codex builds by system cuts the lane that he ordered to full rate. A
  Codex rebuild spends no Claude. Keep part 2 only: `git apply --check` before a lander, and a patch that no longer
  applies goes back to Codex.
- **Disagree, Finding 6 as a code change now.** It reverses his card of the same day. It is his call (section 5).
- **Missed by Gemini:** the provider order itself, and where the claim must live (the top of this page).

## 3. Build order

**Today.**

1. *The order binds every starter.* A ledger field `provider` (codex, gemini, claude) with a verb to set it.
   `start_check.check_facts` parks the ticket for every starter that is not the ordered provider. The Codex lane
   passes `codex`. An ordered ticket never falls to Claude after two failed tries: it waits, and its row says so.
   Test `an_order_to_codex_parks_every_other_starter`: red today; claim, start, hand launch, lane, bundle and a host
   launch after `./sync` each refuse, and the Codex lane takes the ticket. Builder: a Claude builder. The files
   (`start_check.py`, the ledger model, `cli.py`) are apart from Codex's slice 1, so both run now; the proof is a
   refused start on SteveDesktop over ssh.
2. *A stop on Archmagi reaches SteveDesktop.* A stop of an item or a scope sends the host's own stop to each live run
   of that scope on a host. Test `a_scope_stop_reaches_each_host_run`: a record that names a host, a fake runner, the
   stop command goes out. Same builder, same run (one cause). First read which stop failed today: UNMEASURED here.
3. *Slice 1, which Codex builds now:* snapshot, page, shadow plan. Add one row kind: a live run whose provider is not
   the ticket's order. Test: the page shows each account's line and gate verdict, each order, and that row.

**This week.**

4. *One hand door.* `codex_lane.py send <ID>` (and the same for Gemini) replaces the 40-line script and writes the
   lane record. Test: after one hand send, a tick reads `codex_live` and starts nothing. Builder: Codex (one file,
   its selftest decides).
5. *Landers go where Claude room is.* The lander may start on SteveDesktop with the patch in its brief;
   `git apply --check` runs first. Test: Archmagi at its line, SteveDesktop open: the built result lands; a patch
   that no longer applies returns to Codex. Builder: Codex.
6. *Placement by the decision function.* The tick asks the router for each offer with no claim. SteveDesktop is
   asked when Archmagi's account is at its line. Codex sends go to SteveDesktop when Archmagi is over its load line.
   The review pause admits steps that spend no Claude. Tests: Gemini's Finding 1 and Finding 5 tests, and
   `codex_send_goes_to_stevedesktop_over_load`. Builder: Codex for the planner; a Claude builder for the one live
   send on SteveDesktop.
7. *Launch receipts.* An attempt key on each launch, a lookup by the key after a lost acknowledgement, the picked
   account asked again on a local launch, the account on each run record. Tests: Gemini's Finding 3 and Finding 4
   tests. Builder: Codex (fake runner, selftests).
8. *Gemini on Archmagi as a lane kind.* Fresh reads only, the model pinned to a `gemini-` id (`agy` also offers
   Claude models), behind the machine load line. Test: one read lands one record; a launch with no `gemini-` model is
   refused. Builder: a Claude builder (a live `agy` call on Archmagi).
9. *Replay of 2026-12-01* with one count: points erased at a reset while a ticket waited. Builder: Codex.

**Cut.** The Work Desktop exchange (design §Gemini round trip, build steps 7 and 8 as written). A new claim store and
its drained handoff. A router process with its own apply loop. Subtraction of pending demand. Hard daily slices. The
Maturation wrap (step 9). Augur integration beyond the snapshot file (step 10).

## 4. Limits with no danger or no evidence

- "With no approved Gemini reserve rule or fresh meter, automated quota routing to Gemini waits." `agy` has no usage
  read (Gemini's reading §1.2), so this limit never lifts. It names no danger that happened. Replace it: a quota
  refusal by the provider is the reading.
- "Start with the existing review role's serial pickup rule." The named danger is a second claimant on one ticket.
  The claim guards that danger. After step 1 the rule guards nothing: remove it; the machine load line stays.
- "Codex on SteveDesktop needs ... an observed build and return before it joins the matrix." Codex ran there today.
- "Subtract pending demand before admission." No pool has a proved unit; a limit that cannot be computed. Cut.
- The hard daily slice. No danger named. He ended the daily split.
- `min_left_pct: 5` (`list_dispatch.json`, read by `host_room` and `stage_host`). The plan's line through the host
  gate is the guard. The floor names no danger of its own and can differ from the plan. Remove it in step 6.
- "Reuse the Codex probe spacing since reading the meter can itself use allowance." A danger with no measurement
  cited. Cite the reading, or mark it UNMEASURED beside the number.

## 5. The owner's decisions

1. **How much of the Gemini account may the fleet use?** The tool shows no meter. Options: (a) run until Google
   refuses, and count the refusals (recommended); (b) a number of Gemini jobs a day that you name; (c) named trials
   only.
2. **When all six Codex slots are full and Claude points would expire at a reset, may a waiting ticket go to
   Claude?** Options: (a) no, Codex-first tickets wait for Codex (today's rule, from your card); (b) yes, only while
   Burn Mode is on for that Claude account (recommended once the replay of step 9 shows erased points); (c) yes,
   whenever Claude has room.
3. **Is the Gemini sign-in on the Work Desktop the same account as on Archmagi?** Same: the Work Desktop worker is
   cut for good. Different: the worker returns later, as a second pool.

Taken without a card, as the obvious answers: a day's allowance is the room that the weekly plan permits; the router
lives in RimMandrake and Augur reads the snapshot.

Not significant: the sample page uses "allowance" for both a room and a line (name the column `reserve`); design
build order names no boundary page (Codex writes it in slice 1).

## His answers, 2026-12-01

> You may use Gemini like a Claude Max $200/month account (one of our three) at this time. We don't see any Usage bar on that account yet, so for now that's the assumption for spending. Yes, Codex-first tickets may go to Claude if needed except for anything graphical that Claude can't produce. Yes Work Desktop Gemini is same account as Archmagi.

1. Budget Gemini as one Claude Max account until a meter exists. Show its room and reset as UNMEASURED. A provider quota refusal is the first measured admission signal.
2. Codex gets first call on eligible work. When Codex cannot take a Codex-first ticket, a capable Claude route with room can take it. A binding provider order still binds. A ticket whose product is a picture Claude cannot make never goes to Claude.
3. The two Gemini logins draw from one account and get one row and one meter. Step 8 runs on Archmagi. The Work Desktop exchange stays cut.

The 11:33 AM PST order makes a whole Codex run responsible for its own harness, verification and landing whenever the item permits it. A checked patch from the existing split lane can still need a lander.
