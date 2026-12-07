# Boundary: the hand-off record for a kept clone

Code: `src/RimMandrake/rimflow/detached_helper.py` (`return_clone`, `return_all`, `clone_return_handoff`),
`src/RimMandrake/rimflow/handoff_record.py` (`write`, `settle_returned_clone`) and
`src/RimMandrake/rimflow/handoff_routes.json` (the `clone-kept` rows).
Test: `src/RimMandrake/rimflow/selftest_handoff_record_clone.py`.
Item `RIMMANDRAKE_RETURN_KEPT_CLONES_BY_SWEEP_NOT_BY_HAND`. Design: `../design.md` §5.4 and §7.

Offline simulation: yes. The test runs the real return sweep and journal on a temporary pool with a fake evictor.

## ACCEPTS

- Own pool clones whose run has finished, with a hand-off journal on the return host.

## DOES NOT SURVIVE

- A host without the journal keeps its local return evidence in the run record. Cross-host delivery follows §7.
- A journal write fault leaves the return and its run record intact. The sweep reports the write fault with the return.

## PROMISES

- **three-failed-returns-route-one-record-to-operations.** A failed return opens a record for the clone, even when its
  ticket is closed. A retry keeps the same key and retains the failure text. On the third failure `try` reads 3 and
  the record moves from `detached_helper` to `Operations`. A successful return settles the record. A new checkout at
  that pool path starts its own record at try 1. The build instruction for ticket 7 specifies one record. Delivery
  follows the shadow rollout in §7.
