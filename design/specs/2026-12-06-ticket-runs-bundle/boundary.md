# BOUNDARY: a road back counts a live work bundle that holds its item as a live run, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation_autonomy.py` (`ticket_runs`). Item
`RIMMANDRAKE_STOP_SECOND_LAUNCH_ON_A_LEASED_ITEM_ROAD_BACK`. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_ticket_runs_bundle.py`.

The case (2026-12-06): the work bundle `WB-cause-RIMMANDRAKE-TRIAGE-WRECKEDMACHINES-BUILDER-RESOLVED-RUN-TWO-20261206-042705`
held `RIMMANDRAKE_BUILD_WRECKEDMACHINES_RULE_ROWS_LIFT_AND_OLD_SAVE`, and its run worked on SteveDesktop. Archmagi's detached
store held no record of that run. The road back of the Archmagi tick books a live run through `ticket_runs` (promise
`tick-books-a-live-run-on-a-cited-item`, `design/specs/2026-11-22-walk-result/boundary.md`). It read no live run, and it
launched a second builder on the same item. Both runs built the same four rows. The bundle guard `work_bundle.hand_admit`
reads only hand launches.

Offline simulation: no. `ticket_runs` is a read of two stores; the selftest fakes both stores.

## ACCEPTS

- The local detached store (`detached_helper.all_records`) and the bundle store (`work_bundle.all_bundles`).

## DOES NOT SURVIVE (not handled)

- A bundle whose record stays in a live state after its run died: the item reads held until the bundle store marks it
  ended (work_bundle.py ends a bundle when its run on its host has ended).

## PROMISES (each one is owed a test of the same name)

- **local-record.** A launching or running detached record of the item on this machine is returned with its status.
- **live-bundle.** A live bundle (`launching`, `live`, `restarting`) whose members hold the item returns each of its units
  as `running`, or `bundle:<id>` while its run is starting, with no local record.
- **ended-bundle.** An ended or replaced bundle returns no running unit.
- **other-item.** A live bundle that does not hold the item returns nothing for it.
- **blind-bundles.** A bundle store that cannot be read adds nothing; the local records still answer.
