# Polish beside boundary.md (no promise broken; not part of passing)

- `src/RimMandrake/rimflow/selftest_router_sim.py`: `check = unittest.TestCase()` leaves `_outcome` unset under `FunctionTestCase`, so `check.subTest(...)` drops failing case and seed labels. Use a `TestCase` subclass instead (outside reviewer, 2026-12-07).
