# BOUNDARY: a work bundle never takes a ticket that a routed whole job holds on Archmagi

Code: `src/RimMandrake/rimflow/work_bundle.py` (`route_reader`, the routed read at the top of `launch_bundle`) and
`src/RimMandrake/rimflow/whole_jobs.py` (`route_holds`, the `held` command). Tests:
`src/RimMandrake/rimflow/selftest_bundle_route_holds.py`.

Item: `RIMMANDRAKE_GATE_BUNDLE_LAUNCH_ON_UNPUBLISHED_GEMINI_CLAIM`. Evidence: the Conductor's direct Gemini whole job
took `HARNESS_REPAIR_CAUSE_DE655A6A` at 22:23Z on 2026-12-10. Its routing claim was only in Archmagi's Workshop lane
records. Its ledger claim reached origin at 22:36Z, inside its code commit `76455cc0e0`. SteveDesktop's tick read 0
routed claims and launched work bundle `WB-pipeline-test-lane-20261210-222706` on the same ticket at 22:27Z. Two runs
built two fixes (`76455cc0e0` and `bccf7bb9f7`).

## ACCEPTS

- **a-bundle-launch.** `launch_bundle` from the ticket lane's tick or the hand batch (`./pipe bundle`), on either host.
- **archmagis-lane-records.** The `codex_lane` items of Archmagi's dispatcher state, in the states that
  `list_dispatch._codex_bundle_holds` counts as holding (queued, sent, built, landing, unknown).

## DOES NOT SURVIVE

- **a-claim-in-no-record.** A run that holds a ticket by neither a ledger lease that has landed, a detached run record
  on this host, a live bundle, nor an Archmagi lane record. That run is not seen.
- **a-throwaway-store.** With `RM_WORK_BUNDLE_DIR`, `RM_UNDER_SELFTEST` or `RM_DOOR_NO_LIVE_READS` set, or in a
  process whose script name starts `selftest` (a test or a simulation), no live route is read.
- **an-old-archmagi-clone.** Until Archmagi's dispatch clone has the `held` command, the read fails, and SteveDesktop's
  bundles launch nothing (fail closed) until that clone follows origin.

## PROMISES (each one is owed a test of the same name)

- **a-routed-whole-job-holds-its-ticket.** `whole_jobs.route_holds` names each member that a lane record in a holding
  state holds, a routed bundle's members included. The reason names the unit, the provider and the state. A returned
  job holds nothing.
- **off-archmagi-the-read-asks-archmagi.** Off Archmagi, `route_holds` asks Archmagi's `whole_jobs.py held` once. An
  answer without a held map raises; it is never read as an empty set.
- **the-bundle-leaves-out-a-routed-ticket.** `launch_bundle` leaves a routed member out with its reason
  (`left_out`) and launches the rest. When every member is routed, nothing launches (2, why).
- **an-unread-route-launches-nothing.** When the routed claims cannot be read, `launch_bundle` writes no record,
  launches nothing, and returns 2 with a reason that starts `COULD NOT LOOK` and names the cause.
- **a-throwaway-store-reads-no-live-route.** `route_reader()` is None under each test signal (`RM_WORK_BUNDLE_DIR`,
  `RM_UNDER_SELFTEST`, `RM_DOOR_NO_LIVE_READS`, a `selftest*` script), and `whole_jobs.route_holds` with none of them.

## LIMITS

- The read off Archmagi uses `whole_jobs.request`'s existing ssh read limit (`codex_host.SSH_READ_S`). Its danger: a
  stalled ssh would hold the tick. Its evidence: the remote pickup uses the same limit.

## OFFLINE SIMULATION: no

Each promise is one decision on a member list and a record map. Plain tests with handed-in records and a replaced
request decide each promise.
