# BOUNDARY: the day simulation of the decider's whole path, Design Version 0.1.0

Item `RIMMANDRAKE_ADAPT_ROUTER_SIMULATION_TO_NEW_SHAPES` and line `RIMMANDRAKE_TEST_ROUTER_ON_SIMULATIONS_AND_REAL_STARTS`.
Design: `design.md` in this folder and `design/specs/2026-12-08-steering-numbers/inventory.md` (`ticket_lane.gemini_max_live`).
Result of use: `how_it_works_shown_2026-12-08.md` in this folder.

Code: `src/RimMandrake/rimflow/router_day.py` (`Day`, `SCENARIOS`, `report`, `parse_settings`, `main`);
`src/RimMandrake/rimflow/router_sim.py` (the `day` subcommand starts `router_day.py` in a clean process).
Tests: `src/RimMandrake/rimflow/selftest_accept_router_sim_shapes.py`.

## What the simulation runs and what it copies

The simulation runs real code in a temporary folder against a fake clock, fake machines, fake account meters, and fake launchers.
The simulation calls real `list_dispatch.tick`, `work_router.plan`, `codex_lane`, `whole_jobs.record_end`, and `gemini_lane.run`.
The simulation also calls real `control` (route marks, probes, and alarm decisions routed to an in-memory sink), `route_journal`, `handoff_record`, and `left_open_continue.climb_for_end`.

Each report names five copied parts in `COPIES` of `router_day.py`:
Claude run launch (`detached_helper._journal_detached_start`), Claude run end (`detached_helper.end_raw`, `write_end_record`, `_journal_detached_end`), scripted model fates, ticket ledger state (`handoff_record.ledger_state`), and machine meters and loads.
`Day.end_whole` and `Day.journal_lane_end` also copy whole-job result writing and `codex_lane.work`'s list-first route-journal end.
The test `t_copy_matches_live_reading` checks those whole-job outcome, route-journal, and end-evidence copies against current code and the 2026-12-07 live reading.
That test does not check the five `COPIES` entries themselves.

## ACCEPTS

- **a-scenario-name-and-a-setting.** `router_day.py day <scenario>... [--binds on|off] [--set KEY=on|off] [--quiet] [--json]` (or via `router_sim.py day ...`).
  Scenarios in `SCENARIOS`: `ordinary`, `gemini_down`, `account_line`, `climb_once`, `climb_top`, `climb_top_left_open`, `bundle_member_fails`, `bundle_lead_fails`, and `burst`.
  `--set` accepts keys `router.binds` and `climb` with values `on`, `off`, `true`, or `false`.
  `--set router.binds=...` overrides `--binds`.
  A key outside `router.binds` and `climb`, or another value, is refused by name.

## DOES NOT SURVIVE (not promised)

- **a-real-launch.** No unit starts, no model runs, and no real alarm rings.
  The simulation never writes the live ledger, the live control store, or the live journals (checked by `sim-writes-no-live-state`).
- **the-claude-helper-own-continuation.** A Claude run launched by the ticket lane ends through the fake Claude end.
  `left_open_continue.plan` is not run for it (that function returns `"its next act belongs to list_dispatch, which launched it"`).
- **live-store-stops-and-other-hosts.** The simulation initializes a fresh temporary `control.db` under `RM_UNDER_SELFTEST=1` with seeded settings and no live Temporary Stops (such as the 2026-12-20 Codex art-only stop).
  `Day.snapshot` models only `Archmagi` and `SteveDesktop` (Guardian's stored machine name), omitting Work Desktop remote Gemini rooms and live Burn Mode.

## PROMISES (each one is owed a check)

- **all-present-cases-still-pass.** The ordinary day, Gemini route down, account line, climb, and work bundle scenarios each end with at least one start and zero duplicate starts.
- **bound-day-has-no-duplicate-start.** With `router.binds` on, an ordinary day starts no ticket twice at once (counting active, completed, and same-tick overlaps).
- **stuck-gemini-job-climbs-in-the-sim.** With `router.binds` on, a Gemini job whose check fails climbs to a higher Gemini effort, then to another provider, with no route started twice.
- **finished-work-wakes-nobody.** A day in which every run lands writes no record for the Conductor and no Conductor log line.
- **two-settings-compare.** The same scenario with `router.binds` on and off differs on the climb, and the CLI report prints both settings.
- **bound-burst-respects-gemini-slots.** With twelve waiting tickets and the Gemini route open, concurrent Gemini jobs never exceed `control_settings.setting("ticket_lane.gemini_max_live")` (danger: memory on Archmagi), with `router.binds` on and off.
- **a-day-leaves-no-record-to-a-receiver-that-reads-none.** Each record written by a day goes to a receiver with an inbox reader, to nobody, or to the Conductor by design.
  A day later the Conductor's inbox holds no `receiver-late` line.
- **sim-writes-no-live-state.** Every state path of the simulation points inside its temporary folder.
  `router_day.py` redirects nine `RM_*` state paths under `_TMP`, and `t_sim_writes_no_live_state` asserts the six primary paths (`RM_LIST_DISPATCH_DIR`, `RM_DISPATCHER_STATE`, `RM_HANDOFF_JOURNAL`, `RM_ROUTE_JOURNAL`, `RM_CONTROL_DB`, `RM_CONDUCTOR_LOG`).
- **copy-matches-live-reading.** List-first Gemini results (`holds` or `fails`) and routed whole-job results (`done`) match `gemini_lane.py` and `whole_jobs.py`.
  `route_journal.classify_lane_end` and `left_open_continue.end_facts` agree with current code and with the 2026-12-07 live end records.
