# WB-pipeline-reserve-dc84e06ebeddc8ce-20261223-194823

State: done. 1 member, 1 closed.

- `RIMMANDRAKE_RESERVE_STALE_DESIGN_DC84E06EBEDDC8CE`: REAL. `design/specs/2026-12-07-one-decider/reserve_work_boundary.md`
  said that a ticket the Workshop tick refuses is not ready work. `LANE_REFUSES` in
  `src/RimMandrake/rimflow/reserve_work.py` left out `reshape` and `chain_stop`, so such a ticket held back every
  reserve job. Fixed at a29207563ad, test first. The page also gained the rule that drops an unclaimed job at its reset.
  Fresh read sealed; its reader closed three test gaps at c28f4bda23d.

Next: nothing in this bundle.
