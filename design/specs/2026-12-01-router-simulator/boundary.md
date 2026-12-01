# Work Router simulation

PLANNED: RIMMANDRAKE_HARDEN_ROUTER_BY_REALISTIC_SIMULATOR_CODEX_DRIVES_IT_ALL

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
