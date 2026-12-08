# How the one decider works, shown on simulations and on the live lane

Written 2026-12-08 for a reader who did not follow the night. Reading time: about 10 minutes.
Line: `RIMMANDRAKE_TEST_ROUTER_ON_SIMULATIONS_AND_REAL_STARTS`. Design: `design.md` in this folder.

## What the one decider is

The router (`work_router.py`) is the one program that chooses where a piece of work runs: the machine, the provider,
the model and the effort. The ticket lanes (`list_dispatch.py` and the Codex and Gemini lanes) start the work. The
setting `router.binds` says whether the lanes start what the router chose. With `router.binds` off, each lane keeps its
own older rules. With `router.binds` on, each lane starts the router's choice.

When a run ends and the ticket's check still fails, the next attempt uses a stronger setting. The order is: more effort
on the same model, then another provider at the same level, then the next model up, then the Conductor.
The next attempt never repeats a route that the ticket already tried.

## How the simulations work

The day simulation is `src/RimMandrake/rimflow/router_day.py`. Start it with
`python3 src/RimMandrake/rimflow/router_sim.py day <scenario>... [--set router.binds=on|off]`.
The simulation runs the real code of the ticket lane, the router and the Codex and Gemini lanes. The simulation also runs the real code of the route marks, the route journal, the hand-off records and the stronger next attempt. A fake clock, fake machines, fake account meters and fake launchers replace the outside
world. The simulation writes nothing in the live ledger, the live control store or the live journals (a test checks this).

The simulation copies five things and does not run their real code. Each report names them:

- the launch of a Claude run (a copy of the systemd start);
- the end of a Claude run (a copy of what `detached_helper.py` writes at its end);
- the work of the model (each run has a scripted end);
- the account meters and the machine loads (fixed numbers that a scenario sets);
- the ledger state of a ticket (open until the simulation closes it).

A test checks each copy against the real code or against a real record of 2026-12-07
(`selftest_accept_router_sim_shapes.py`, test `copy_matches_live_reading`).

Each scenario ran twice: with `router.binds` on and with `router.binds` off. Both readings are below.

## Scenario a: an ordinary day with the present queue

- **What went in.** A day of 8:00 to 20:00. The present queue as a copy: two tickets that the Work Desktop worker holds,
  four tickets that name an act that their filer owes, two Claude mod builds under the Claude start pause, and 16 ordinary tickets that arrive through the day.
  Claude start pause on. Codex under its leave line.
- **What the router decided and why.** Gemini on Archmagi for each ticket that Gemini can take: "unordered Sonnet-class
  offline work and this machine has Gemini room". The tickets that the Work Desktop worker holds, the owed acts and the
  paused Claude builds each waited, with their own reason in the line.
- **What ran.** 17 starts. 11 tickets landed at the first start. 2 tickets failed their check once; each next start used
  `xhigh` effort and landed. 2 runs were killed by the system; each ticket started again with no trial spent and landed.
  At most 2 Gemini jobs ran at one time.
- **How the result came back.** Each run's end wrote a route-journal line and a hand-off record. A finished ticket wrote
  a record to nobody. The Conductor received no record.
- **Compared with the design promise.** Matches. `router.binds` on and off read the same on this day, because no ticket
  failed twice.
- **Idle time with work waiting.** 4.67 hours of the simulated day. All of it was work that waited for a reason that a
  program can read (the Claude pause, a worker's hold, an owed act).

## Scenario b: the Gemini route fails for its own reason in the middle of the day

- **What went in.** Twelve tickets across the day. At 10:00 the program `agy` goes missing on Archmagi (its path loses
  `~/.local/bin`). At 13:00 it comes back.
- **What the router decided and why.** Before 10:00: Gemini on Archmagi. At 10:00 the run that was live ended with "the
  program agy was not found; the run is void". The route was marked down once, and the router said "no route now:
  Archmagi: agy program not found; SteveDesktop: Gemini CLI or sign-in marker is missing". No ticket started on a route
  that was marked down.
- **What ran.** 13 starts. 12 landed at the first start. 0 failed. The void run spent no trial.
- **How the result came back.** One alarm for the marked route (not one per ticket). At 13:00 the probe saw `agy` back,
  the mark ended, and the four free slots filled at once. The next tickets waited with "its 4 Gemini slots are full".
- **Compared with the design promise.** Matches: marked down once, one alarm, a probe, no work lost, no work started on a
  dead route. The simulation read 3.17 idle hours with `router.binds` on and 3.0 with `router.binds` off. The extra 0.17
  hours is the time from the return of `agy` to the next tick.

## Scenario c: one account reaches its leave line while work waits

- **What went in.** The `steven` Claude account at 16% left against a leave line of 30%. Eight Claude tickets waiting. At
  noon the account resets to 95%.
- **What the router decided and why.** Seven tickets started on Sonnet while the account had room. The eighth ticket waited: "no route now: wait for a Claude
  host with room on its plan account". Below the line no new Claude work started.
- **What ran.** 8 jobs, all landed at the first start. The eighth started at 12:00 after the reset.
- **How the result came back.** Each end closed its ticket. No record went to the Conductor.
- **Compared with the design promise.** Matches: the account plan decides, and no program switched an account by hand.
  `router.binds` on and off read the same.

## Scenario d: a run is stuck and the next attempt is stronger; a run fails at each level

Two cases of one ticket.

**d1, the next attempt succeeds.**

- **What went in.** One ticket. The first Gemini run ended and the check still failed.
- **What the router decided and why.** With `router.binds` on: the second start used the same provider at a higher effort
  (Gemini at `xhigh`). The reason was "the run ended and the check still FAILS".
- **What ran.** 2 jobs. The second landed. With `router.binds` off, the second start was a plain second try at the same
  effort (it landed in the simulation because the scripted second run succeeds). The design promises this one difference: only a bound lane makes the next attempt stronger.
- **How the result came back.** One journal line for each start; the second line names the stronger route.

**d2, a run fails at each level to the top.**

- **What went in.** One ticket whose check fails after every run.
- **What the router decided and why.** First Gemini at `high`, then Gemini at `xhigh`, then another provider on the same
  rung (Claude Sonnet at `high`), because Gemini was already tried at both efforts. No route started twice.
- **What ran.** 3 jobs, 2 failed. The last Claude run ended with no note that says what to do next.
- **How the result came back.** The ticket stopped with "run ended with no LEFT OPEN note and no wait, and the check
  still fails". The simulation read 12.33 idle hours and no hand-off record and no line for the Conductor.
- **Compared with the design promise.** Partly. The attempts climb as promised. The end is not proven. The design says
  that the top of the ladder goes to the Conductor. In the simulation nobody was told. The simulation does not run the
  helper's own end step (`left_open_continue.plan`), which is where the real code writes the Conductor line. So the
  simulation cannot show the real result. The list of open connections below holds this as connection 5.

## Scenario e: a work bundle of five tickets where one member fails

- **What went in.** Five tickets of one system. In one case the fourth ticket fails its check; in the other case the lead
  ticket fails.
- **What the router decided and why.** With `router.binds` on, the five tickets went as one whole job on one Gemini route
  ("joins the Gemini bundle ... that the lead ticket leads this tick"). With `router.binds` off, the old path started
  each ticket as its own job.
- **What ran (member fails).** With binds on: 3 jobs (the bundle, then the failed member again at `xhigh`). 4 members
  closed with the bundle's end; the failed member stayed open and started alone, one step stronger, and landed.
  With binds off: 6 jobs for the same five tickets.
- **What ran (lead fails).** With binds on: 2 jobs. With binds off: 6 jobs.
- **How the result came back.** The bundle's end wrote one end line for each member from that member's own check.
  A member that failed never closed by the bundle's result.
- **Compared with the design promise.** Matches: one route for a whole bundle, and one member's failure does not fail or
  restart the other members.

## What the simulation found, and the fixes

Three faults showed in the simulations. Each was fixed test first, and each was landed on main.

1. **Twelve Gemini jobs started in one tick with `router.binds` on** (a burst scenario of 12 waiting tickets). The older
   path stops at 4 Gemini jobs at once, because each Gemini job uses memory on Archmagi. The bound path did not check.
   Fix `817a893813`: a bound start checks the machine's Gemini slots first; with 12 waiting tickets, 4 start. Test:
   `bound_burst_respects_gemini_slots`.
2. **A finished run on an open ticket wrote a record to `list_effect`, and no program reads that inbox.** After 24 hours
   the records would have become an overdue line for the Conductor. Fix `cc38cfb718`: the table row now sends this record
   to nobody, because the ticket lane runs the ticket's check on its own each tick. Test:
   `a_day_leaves_no_record_to_a_receiver_that_reads_none`. The 9 live records of that kind were settled by hand.
3. **The simulation itself had gaps** (a stale shared state between days, a bundle that never closed, a hidden hand-off).
   Each was repaired in `f513daaab1` and its tests.

## The real starts

**State at the end of my work: `router.binds` is on.** I switched it on at 12:25 AM PST 2026-12-08 as the Conductor's act,
with the command `./pipe set router.binds true --per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM --why "..."` (act
`ct_000814`). The undo is `./pipe undo ct_000814 --why "<reason>"` or `./pipe set router.binds false --why "<reason>"`.
`router.route_marks` was already on (act `ct_000813`).

What the live lane did after the switch:

- **What went in.** The live queue: 146 tickets. 7 Gemini jobs were running. The router's plan had one row with a
  provider: a Claude run on SteveDesktop.
- **What the router decided and why.** The Claude run waited: "no route now: wait for a Claude host with room on its plan
  account". The Claude start pause (the user's order of 12:05 AM PST 2026-12-06) holds every Claude start. The router's
  text names the room of the plan account, and does not name the pause. The router's text gives a wrong reason. The list of open connections below holds it as connection 4, a nit. The result is right: nothing started.
- **What ran.** No new start in the first tick after the switch. The Gemini lane was full, Claude was paused, and Codex
  is under its leave line (no new Codex job is allowed to this line).
- **Real starts watched.** See the end of this page. The order of this line asks for six real starts on two providers. The live lane cannot
  supply that now, because two of the three providers are closed by the user's order or the account plan. The simulation
  covers the Claude route instead.

The live units run the last verified commit (`29c97936af44` of 10:15 PM PST), not the newest commit. The tip check is a program that runs the selected tests of each new commit on main. A commit becomes verified when the tip check passes it and moves the pointer. The user's card of 2026-12-04 made the live clone run the last verified code on purpose. So the two fixes above are not live yet. The live lane has no Gemini slot
check for bound starts until the tip check advances the pointer. The risk is low now: the router's plan has no Gemini row at this moment, and the older path
already holds 7 live Gemini jobs, so the lane is full. The setting can be switched off at once.

## The connections: who writes, who reads, and what stays open

I drew each hand-off from the code. The writers are the 21 writers in `handoff_writers.json` (all live). The reader of
each receiver is in `handoff_routes.json`.

Repaired:

- A done run on an open ticket: wrote to a receiver that no program reads (`list_effect`). Now to nobody. (`cc38cfb718`)
- The end of a detached run reached the Conductor as a free-text line and not as a record. Another run repaired it
  (`aa64c304696`).
- Bound Gemini starts had no slot cap. (`817a893813`)

Open:

1. **The live units do not yet carry the fixes.** Reason: the live clone runs the tip-checked pointer. Who repairs: the
   tip check advances the pointer by itself when its checks pass. No hand act is allowed or needed.
2. **`router.reservations` is not in the control store** (`./pipe settings` says MISSING, and names the migration row).
   Reason: no code that I changed reads it. Who repairs: the worker of ticket `RIMMANDRAKE_ROUTER_NAMES_MODEL_AND_EFFORT_STEP_TWO`, which builds the second stage of the router.
3. **The receivers `run_end_class` and `seat_restart` have no program that reads their inbox.** A record to them would
   become an overdue line after 24 hours. No live writer sends one now. Who repairs: the worker that adds the first such writer. The line is on `design/specs/2026-12-07-one-decider/polish.md`.
4. **The wait reason of a ticket under the Claude start pause reads "wait for a Claude host with room on its plan account".**
   The cause is the pause. The start is right; only the words are wrong. The line is on `design/specs/2026-12-07-one-decider/polish.md`.
5. **The end of a ladder that tops out on a Claude run has no proof.** The simulation cannot run the helper's own end
   step, and in the simulation the ticket ended "stopped" with nobody told. The real step writes a Conductor line
   (`climb_conductor`). Who repairs: a live test on the first ticket that tops out. Until then this connection is unproven.
6. **Real starts on a second provider were not possible tonight.** Claude starts are paused by the user's order, and
   Codex sits under its leave line. The router's Claude route is proven in the simulation only.

## How to look again

- Run a day: `python3 src/RimMandrake/rimflow/router_sim.py day ordinary gemini_down account_line climb_once climb_top bundle_member_fails burst`.
- Compare the two settings of one scenario: add `--set router.binds=on` and then `--set router.binds=off`.
- Read the live journal: `python3 src/RimMandrake/rimflow/route_journal.py card --days 1` on Archmagi.
- Switch the bound lanes off: `./pipe set router.binds false --why "<reason>"`.
