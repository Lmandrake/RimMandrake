# Sealed dispatch test repairs

Code: `src/RimMandrake/rimflow/acceptance/sealed_dispatch_test_repairs_accept.py`.

## ACCEPTS

The Workshop pause and whole-job hold selftests in the same checkout. The acceptance check uses
offline fixtures for the two dispatch hosts and supplies an empty host ledger.

## DOES NOT SURVIVE

If the Shape fault can no longer be planted at the pause gate, the check reports that it could not
plant the fault and exits with an error.

## PROMISES

- **shape-pause-test-catches-a-start.** The pause selftest passes on the unmodified dispatcher, including a
  Shape start with the pause off on each host. With a copy of the pause gate changed to let Shape through,
  the selftest reports an unexpected Shape start with the pause on for both Archmagi and SteveDesktop.
- **whole-job-hold-test-runs-with-an-empty-ledger.** The whole-job selftest uses replayed tickets to show
  that incidental title and prose mentions clear the hold check and that an explicit mod home or mod
  path applies the hold, including a mod path on a ticket with a pipeline home. It passes with an empty
  host ledger.

Run `python3 src/RimMandrake/rimflow/acceptance/sealed_dispatch_test_repairs_accept.py` from the repo root.
