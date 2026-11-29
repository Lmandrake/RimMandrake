# WB-pipeline-read-machinery-20261129-103111

State: done. Reviews read; test gap fixed at 7c68fb6d85; review records published. 3 members, each a blind review of a new boundary page.

- `RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_701891E52C_BLIND` (design/specs/2026-11-29-level-idle-designer-clone/boundary.md):
  no Problem in `role_launch.py` (`concepts_behind`, `level_idle_clone`). One test gap: a `concepts_behind` that names a
  concept equal in both clones passed `t_idle_clone_levelled` (planted `if True:`; PASS). The test gained ModSame: FAIL on
  the planted fault, PASS on the real code. selftest_designer_chain PASS.
- `RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_A30E772D20_BLIND` (design/specs/2026-11-29-ceiling-raise-free-game/boundary.md):
  no Problem; selftest_ceiling_raise ALL PASS.
- `RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_DB9524993B_BLIND` (design/specs/2026-11-29-conductor-waits-taken-by-run/boundary.md):
  no Problem; selftest_conductor_waits_taken PASS; live take_check.py rc=0. Two polish lines beside the page.

Next: nothing in this bundle; each member closes on its holds check.
