# Polish: one decider

- `design/specs/2026-12-07-one-decider/route_down_boundary.md`: move the `a_failed_scratch_clone_never_marks_a_route` promise bullet (L68-L71) from under `## Offline simulation: yes` into `## PROMISES` so `boundary_check.py` counts 7 of 7 instead of 6 of 6.
- `src/RimMandrake/rimflow/selftest_accept_closed_dependency.py`: in `lost_next_step()` (L375-L382), `chain_stuck` is filed with a comment about seeding `kind_since` and a depth>=2 parent chain, but neither is seeded and `chain_stuck` is never asserted in `no_end` (`chain_stop` is already covered by `selftest_closed_dependency.py`).
