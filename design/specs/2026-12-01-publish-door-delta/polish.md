# Polish: the publish door (page boundary.md)

- `src/RimMandrake/Utils/selftest_publish_delta.py`: risk: if a bounded refresh stopped telling its child checks to pass
  the publish check slots, both bounded-refresh cases pass while slots are free, and the verifier would wait behind
  publishes. Repair: fill the shared slots in the fixture and assert the checks still complete (fresh read of
  8f73028b00, test gap).
