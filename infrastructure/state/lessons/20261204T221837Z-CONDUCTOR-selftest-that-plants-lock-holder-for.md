A selftest that plants a lock holder for a fixed N seconds and expects another process to reach the lock inside N goes red in the niced, CPU-capped verifier slice; hold the lock until the other process says it waits, then release (selftest_treecheck_slots, twice on 2026-12-04).
home: design/specs/2026-12-01-publish-door-delta/polish.md
