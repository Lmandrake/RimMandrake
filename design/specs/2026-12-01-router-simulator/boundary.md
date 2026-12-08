# Work Router simulation

Code: `src/RimMandrake/rimflow/router_sim.py`.

Offline simulation **yes**. An event clock, independent machine views and fake effect
receipts let the real Work Router, account plan, starter guard and stop fan-out run
without a meter poll, SSH, a provider launch, a game or a live control-store write.
Run the checks with `python3 src/RimMandrake/rimflow/selftest_router_sim.py`.

## Accepts

A scenario specifies an epoch, ordered events in seconds from that epoch, and
observable checkpoints. Each test starts with fresh state. At one timestamp the
file order breaks ties. Tests may permute those arrivals, including a change
between a plan and its later pickup. Host clocks affect observations. They
cannot move the event clock backward.

A replay names its record and distinguishes input readings from output observations.
Where a record ends at a checkpoint, later quota or run state is unknown.
The first account trace ends at 12:35:33 PST on December 1.

## Failures outside the simulation

A shadow suggestion is evidence about placement. The simulator also reads the
production Workshop lane to test its send and landing decisions. The simulation cannot prove atomic production claim and grant,
external provider admission, real process termination, network delivery or git
landing. Point spend and synthetic durations are inputs. They cannot estimate real
jobs or convert one provider's percentage points to another's.

## PROMISES

- **history_checkpoints_use_real_decisions.** Replay calls the production planner, lane or starter guard for the decisions under test. Scenarios cite their source. Reported observations stay distinct from fixture inputs and expected results.
- **recorded_account_passes_calibrate.** A frozen Dec 1 account trace replays raw meter samples with accepted plan revisions and compares the original pass decisions. Explicit fixes and missing observations are named in the trace.
- **event_arrival_and_pickup_are_distinct.** A plan, owner order, ledger delivery, pickup and run receipt can arrive in different orders. A lost acknowledgement preserves the attempt until a terminal receipt or proof of no start. Receipts name attempts, and an older attempt cannot end its successor.
- **quota_truth_and_observations_are_distinct.** Weekly and short-window resets and live spend change the pool. Observations keep their own sample age, reading and reset identity. A new view does not renew an old meter.
- **stop_checks_each_machine.** A stop exercises the real host fan-out against fake transport. A remote run can be live without a local record. A lost reply leaves its state unknown. A stop blocks later starts on a reached host until its scope is released.
- **adversarial_events_are_reproducible.** Seeded orderings and named minimal scenarios exercise the same code. The failing seed and events can be replayed.
- **review_counterexamples.** Busy clones count against room, a stale follower notice cannot grant a start, and dependency and stop regressions fail when their production guards are removed.
- **planted_faults_turn_checks_red.** Provider-order, line, stale-reading and remote-stop faults are exercised in isolation against the scenarios. A survivor fails the mutation check.
- **sim_runs_the_real_plan_and_lane_code.** The simulator sets `router.binds` on or off for a run and runs the real `work_router.plan`, `list_dispatch.ready_bundles`, `list_dispatch.router_reading`, `list_dispatch.decide`, `list_dispatch.lane_hold` and `codex_lane.plan` against fake clocks, machines, meters and launchers.
- **sim_end_is_a_real_handoff_record.** `Simulation.finish` supports every outcome of the end record (`landed`, `clone_unlanded`, `failed_check`, `left_open`, `killed_system`, `no_end_record`), builds a real hand-off record through `detached_helper.end_raw` and `left_open_continue.end_evidence`, normalises and routes it through `handoff_record.normalise` and `handoff_record.route` against `handoff_routes.json`, and counts every record routed to the simulated Conductor.
- **sim_climb_is_the_real_ladder.** A `failed_check` end invokes the real `codex_lane.climb_routed` and `left_open_continue.climb_for_end` against `effort.py`, records every route in `routes_tried`, and advances the ticket to the climbed route or escalates to the simulated Conductor at the end of the ladder.
- **day_command_prints_idle_and_waiting.** `router_sim.py day <cases or recorded day> [--set key=value]` runs a simulated day under the requested settings and prints jobs started, landed at first start, landed after a climb, failed, waiting counts by reason, unused machine and account hours while compatible work waited, simulated Conductor record count, duplicate starts (must be 0), and named copies of logic.
- **sim_never_touches_live_state.** Simulation runs never start a real run, never read or write the live ledger, live control store, live hand-off journal, or live Conductor log, and never ring an alarm.
- **each_copy_of_logic_is_named_and_checked.** Every piece of logic copied by the simulator instead of calling live I/O-bound production helpers is named in `router_sim.COPIED_LOGIC`, listed in the `day` output, and verified against the real production code on a recorded case by `router_sim.verify_copied_logic()`.
