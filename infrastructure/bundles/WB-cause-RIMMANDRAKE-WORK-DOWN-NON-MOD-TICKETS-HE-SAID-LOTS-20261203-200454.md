# WB-cause-RIMMANDRAKE-WORK-DOWN-NON-MOD-TICKETS-HE-SAID-LOTS-20261203-200454

Members: `RIMMANDRAKE_SEE_MOD_WORK_WITHOUT_MOD_HOME_BEFORE_LANE_OFFERS_IT` (one group).

## Group 1: a homeless child reads its parent's home

- Class: REAL. A ticket with no home and no mod path or heading was read as list work even when its `caused_by`
  parent had a `mod:` or `game:` home.
- Home: `pipeline:list-dispatch`. Shape: one check part (`cmd:` the new test, then `selftest_one_mod_rule.py`).
- Test: `t_a_homeless_child_reads_its_parents_home` in `src/RimMandrake/rimflow/selftest_one_mod_rule.py`. The test
  failed 5 checks before the fix and passes after it.
- Fix: `model.link_parent_homes` (runs at replay), `mod_work.of` key `parent` with `parent_reading`, `hold_reading`,
  `list_dispatch.game_work` and `work_mods`. Page promise `a-homeless-child-reads-its-parents-home` in
  `design/specs/2026-12-02-noon-holds-off/boundary.md`.
- Ledger: homes written at 9c2398667b for 4 tickets. `RIMMANDRAKE_BIND_HELD_SCENE_TICKETS_TO_MOD_HOMES` closed
  (same cause).
- Published 2f186252220e. Fresh read sealed: the reader closed a test gap (replay through model.replay) and fixed an older
  model.py fault (reading_settled on a no-code reclose) at 190614d3d7, and flagged model.py. Outcome check green.
- State: done; the item closes at 2f186252220e.
