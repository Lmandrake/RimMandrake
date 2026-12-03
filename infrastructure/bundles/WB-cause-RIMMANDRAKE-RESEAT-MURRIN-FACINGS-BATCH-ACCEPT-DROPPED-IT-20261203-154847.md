# WB-cause-RIMMANDRAKE-RESEAT-MURRIN-FACINGS-BATCH-ACCEPT-DROPPED-IT-20261203-154847

State: done. 1 member, 1 closed.

- `RIMMANDRAKE_EXEMPT_INHERITED_DEPARTURE_KEPT_SIDE_BLOCKS_VIEWS`: class REAL (run fb2_20261202_a: Murrin REGEN on the
  sole finding DEPARTURE_MISSING that the kept east also lacks). Test `selftest_kept_facing_departure.py` red (9 fails),
  then green. Fixed at 13788ebf35: card key `kept_facings`; DEPARTURE_MISSING `polish_when_kept_facing_shares`
  (severity@v8, criteria ledger CL-050); page design/specs/2026-12-03-art-eval-kept-facings/boundary.md (CLEAN).
  Fresh read: one TEST GAP, repaired by the reader at 83d37bb9a5. Live reading: test run kfd_20261203_kept_east
  (4d67896a47), Murrin fb2-r1 with kept east ACCEPT, the departure classed polish with inherited_from [east].
  Shaped with `cmd:python3 src/RimMandrake/Utils/art_eval/selftest_kept_facing_departure.py`.

Next: nothing in this bundle. The production judgement of the Murrin candidate belongs to
RIMMANDRAKE_LAUNCH_FRONT_BACK_REDRAW_FIVE_CREATURES_HE_PICKED (noted there).
