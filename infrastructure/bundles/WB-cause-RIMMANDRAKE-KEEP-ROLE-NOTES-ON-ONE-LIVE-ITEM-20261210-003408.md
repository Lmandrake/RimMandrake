# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261210-003408

State: done. 1 member, 1 done.

- `RIMMANDRAKE_FIX_TIP_CHECK_RED_4C81A81B`: class REAL (true reading, already cleared). The ring at tip d6a904adede0
  read `selftest_codex_runner.py:403` reading the live `rimflow/dispatcher_schedule.json` (added by 14b3ec8ae8); commit
  9e19068b8c removed the read before this run. The sweep read the live promise kept at 2026-12-10T00:33:58Z.
- Fold of the item's second outage: the publish door's 120 s budget deferred the 3 s lint
  `selftest_tests_read_no_live_settings.py` for 14b3ec8ae8 (371 checks deferred, publish_door.jsonl). Commit 0314221cec
  adds row key `door_first` (the danger it guards) to `publish_tree_checks.json`; `publish._budgeted_checks` fits such a
  check first; promise `door_runs_a_class_guard_first` on design/specs/2026-12-04-test-time-budgets/boundary.md; test
  `selftest_test_budgets.py::t_door_runs_a_class_guard_first` red on the pre-fix publish.py, green after (53 PASS).
  Guard recorded (6cbb5c1461), pass verified (4c1d1c7fdb). The door of 0314221cec ran the lint (rc 0, not deferred).
- Fresh read: none owed; publish.py, publish_tree_checks.json and selftest_test_budgets.py are FLAGGED.
- Re-close at 0314221cec waits on a tip-check reading newer than the commit (due within 2 h); the item is done already.

Next: nothing in this bundle.
