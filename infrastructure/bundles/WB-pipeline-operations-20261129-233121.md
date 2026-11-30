# WB-pipeline-operations-20261129-233121

State: done. 1 member, 1 closed (fixed).

- `RIMMANDRAKE_COUNT_TRUE_ALARM_RING_NOT_AS_DEAD_FIX`: step A kept (filed 2026-11-29; the gate had no ring class).
  Step B shape: `cmd:python3 src/RimMandrake/rimflow/selftest_true_reading_ring.py`, seen red before the fix.
  Step C fixed at c5f228dd30: `rimflow close --ring-class true-reading` (model.py `ring_unclear`,
  `_take_back_true_rings`, `as_true_reading`; cli.py `_true_reading_gate`) takes back the deaths since the debt was
  last settled, once the alarm has read clear since its newest ring, and needs `--evidence`. `tool-fault` or no class
  still meets the guard gate. Page: design/specs/2026-11-29-true-reading-ring/boundary.md (6 of 6 promises).
  Red on 5 planted faults; the live ledger folds the same under the old and new model (11281 items).
- Fresh reader: RIMMANDRAKE_READ_FIX_C5F228DD30_WITH_FRESH_EYES. Blind review: RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_C5F228DD30_BLIND.
- Lesson 20261129T204819Z-BENCH-alarm-ring-true-reading-no-guard.md corrected: the path is now the ring class.

Next: nothing for this bundle.
