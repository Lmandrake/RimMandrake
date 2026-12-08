# BOUNDARY: the day simulation of the decider's whole path, Design Version 0.1.0

Item `RIMMANDRAKE_ADAPT_ROUTER_SIMULATION_TO_NEW_SHAPES` and line `RIMMANDRAKE_TEST_ROUTER_ON_SIMULATIONS_AND_REAL_STARTS`.
Design: `design.md` in this folder. Result of use: `how_it_works_shown_2026-12-08.md` in this folder.

Code: `src/RimMandrake/rimflow/router_day.py` (`Day`, the scenarios, `report`, `main`);
`src/RimMandrake/rimflow/router_sim.py` (the `day` subcommand starts `router_day.py` in a clean process).
Tests: `src/RimMandrake/rimflow/selftest_accept_router_sim_shapes.py`.

## What the simulation runs and what it copies

The simulation runs the real code of `list_dispatch.tick`, `work_router.plan`, `codex_lane` (the whole-job send, the end,
the climb), `whole_jobs.record_end`, `gemini_lane.run`, `control` (route marks, alarms, probes), `route_journal`,
`handoff_record` and `left_open_continue`, against a fake clock, fake machines, fake account meters and fake launchers,
in a temporary folder. Each report names the parts that it copies (`COPIES` in `router_day.py`): the launch and the end of
a Claude run, the work of the model (each run has a scripted end), the meters and loads, and the ledger state of a ticket.
Each copy is checked against a reading of the real code or against a fixed live reading in the test
`copy_matches_live_reading`.

## ACCEPTS

- **a-scenario-name-and-a-setting.** `router_day.py day <scenario>... [--binds on|off] [--set router.binds=on|off]`.
  A key outside `router.binds` and `climb` is refused by name.

## DOES NOT SURVIVE (not promised)

- **a-real-launch.** No unit starts and no model runs. The simulation never writes the live ledger, the live control
  store or the live journals (the test `sim-writes-no-live-state`).
- **the-claude-helper-own-continuation.** A Claude run that the ticket lane launched ends through the copy of the end;
  `left_open_continue.plan` is not run for it (it returns "its next act belongs to list_dispatch").

## PROMISES (each one is owed a check)

- **all-present-cases-still-pass.** The ordinary day, the day with the Gemini route down, the account line, the climb,
  and the work bundle scenarios each end with a start and with no duplicate start.
- **bound-day-has-no-duplicate-start.** With `router.binds` on, an ordinary day starts no ticket twice at once.
- **stuck-gemini-job-climbs-in-the-sim.** With `router.binds` on, a Gemini job that fails its check is started again at a
  higher effort, then on another provider, and no route is started twice.
- **finished-work-wakes-nobody.** A day in which every run lands writes no record for the Conductor.
- **two-settings-compare.** The same scenario with `router.binds` on and off reads differently where the design says it
  does (the climb), and the report prints both.
- **bound-burst-respects-gemini-slots.** With twelve waiting tickets and the Gemini route open, no more Gemini jobs run at
  once than `codex_lane.GEMINI_MAX_LIVE` (its danger is memory on Archmagi), with `router.binds` on and off.
- **a-day-leaves-no-record-to-a-receiver-that-reads-none.** Each record that a day writes goes to a program that reads
  its inbox, to nobody or to the Conductor by design; a day later the Conductor's inbox holds no `receiver-late` line.
- **sim-writes-no-live-state.** Every state path of the simulation is in its temporary folder.
- **copy-matches-live-reading.** The result that a list-first Gemini job writes (`holds` or `fails`), the result that a
  routed job writes (`done`), the route journal's reading of both and the form of a whole-job end's evidence agree with the
  real code and with the live end records of 2026-12-07.
