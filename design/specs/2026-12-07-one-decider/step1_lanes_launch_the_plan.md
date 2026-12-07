# Step 1: the ticket lanes launch what the router chose

Draft of 2026-12-07, by the Conductor, for the user's review. Not filed as a ticket and not sent to a builder.
Part of `design.md` beside this page (Design Version 0.3.0). The user's word for this step, 2026-12-07: "Yes, I
think we need that part no matter what. Go ahead and start designing that up."

## What is true today (measured 2026-12-07)

- `work_router.py plan` gives each ready ticket a machine, a provider and an account, with a reason. At 3:55 PM
  PST it listed 7 ready tickets: 4 placed on Archmagi with Gemini, 3 with the reason that no route was open.
- No program launches from that plan. `work_router.py` names its plan "shadow".
- The ticket lane (`list_dispatch.py`) chooses by its own rule (`pick_model`) and launches Claude runs. The Codex
  and Gemini lane (`codex_lane.py`, `gemini_lane.py`) and the Work Desktop worker (`gemini_worker.py`) pick their
  own tickets. The user and the Conductor place the rest by hand (`work_router.py send`).

## The change

1. One setting in the control store, `router.binds` (on or off), read with `./pipe settings`.
2. When the setting is on, the ticket lane asks the plan for each ready ticket, before its own rule:
   - a row with a route: the lane starts the ticket on that route. A Claude route uses the lane's present
     launch. A Gemini or Codex route uses the present whole-job send (`work_router.py send`, which is
     `codex_lane.send`).
   - a row with no route: the lane starts nothing for that ticket and shows the router's reason as the wait.
3. When the setting is on, the Codex lane, the Gemini lane and the Work Desktop worker take a ticket only when the
   plan gave that ticket to them.
4. When the setting is off, each lane does what it does today. The off switch is the way back; it needs no other
   step.
5. The word "shadow" leaves `work_router.py` when the setting is on by default.

Step 1 changes no model choice. The lane's `pick_model` still names the model of a Claude run. The model and the
effort move to the router in step 2.

## What is deleted in the same change

- The provider part of each lane's own pick, once the setting has been on for one week with the reading below at
  zero. Until then that code is the off switch.

## The test, red first

`selftest_router_binds.py`, with a fake plan and fake launchers, on the real lane code:

- a ticket that the plan gives to Gemini is started by the Gemini send and by no Claude launch;
- a ticket whose plan row has no route is not started, and its wait shows the router's reason;
- a ticket that the plan gives to Claude is not taken by the Gemini worker or the Codex lane;
- with the setting off, the lane's choice is the same as today (the present lane selftests stay green).

## How we know that it works, or that it is in the way

- Works: `work_router.py agreement` (the plan against the launches of the day) reads no disagreement, and the
  count of hand sends by the user and the Conductor falls.
- In the way: a ready ticket waits while `./acct can-use` says yes for an account that could take it. The present
  check of idle assets (`idle_assets_check.py`) reads this.

## The danger

A fault in the plan stops every ticket start, where today a fault stops one lane. The guard is the off switch of
point 4, and the reading of `idle_assets_check.py`.

## Offline simulation: yes

The real lane and router code runs against fake launchers and the cases of `router_sim_cases.json`.

## Not known yet

- The exact place in `list_dispatch.launch_kinds` where the lane asks the plan. The builder reads it and names it
  in the ticket's first note.
- Whether a work bundle is asked as one ticket or member by member. First answer: member by member, and a bundle
  whose members get different routes is not formed.

## What comes after step 1

Step 2: the router names the model and the effort. Step 3: the mod stage runs, the judges and the Conductor's
hand launches ask the router. Step 4: a route that is down is marked once, with one alarm. Step 5: a job whose run
ended with a failed check climbs one step.

The end of a run is not part of this page. The hand-off record
(`design/specs/2026-12-06-pipeline-integration/design.md`, live since 2026-12-07) carries each program's result to
the program that acts next. Step 5 reads that record; it builds no second one.
