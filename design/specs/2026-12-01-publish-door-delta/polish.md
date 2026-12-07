# Polish: the publish door (page boundary.md)


- `src/RimMandrake/Utils/door_reads_refresh.py` risk: moves the promise publish_charges_its_own_delta (a design change, not a polish): a refresh pass after a code landing costs about 38 CPU-minutes because it re-runs every blind record (63 of 156 tests on 2026-12-07 05:52-06:19 PST) on any `pipeline_scope` change, and a rerun cannot make a blind record decide (`door_reads.freshness`). The cut, re-running a blind test only when the range touches its captured reads, its imports or its declared inputs, would leave unrun a blind test whose unseen input changed, which the door also leaves out; the refresh is its only run at the tip.
