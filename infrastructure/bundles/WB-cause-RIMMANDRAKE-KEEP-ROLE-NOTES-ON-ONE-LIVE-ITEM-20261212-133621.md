# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261212-133621

State: done. 1 member, 1 closed.

- `RIMMANDRAKE_FIX_TIP_CHECK_RED_C17EA340`: class REAL (second ring, tip 0f908387d086). The red itself (a whole-folder
  glob in `src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_flowworks_source_patterns.py.json`, landed by
  7f4bb05f72) was cleared by 482cd6b3dc; `tests_name_their_part.py check` rc=0 (531 read, 0 refused) at c441fcef98.
  Root cause: the door of 7f4bb05f72 began with 0 s left for checks (landing reserve 145 s against the 120 s door
  budget) and deferred the 0.5 s guard to the tip check. Shaped (2 parts) at be38367e72. Fixed at 63ce66c47a:
  `publish._budgeted_checks` runs a `door_first` guard of `test_budget.CHEAP_S` or less with no deadline
  (door_never_defers_a_cheap_class_guard, page design/specs/2026-12-04-test-time-budgets/boundary.md); the
  `tests_name_their_part.py` tree-check row names its `door_first` danger; `selftest_test_budgets.py` refuses an
  unknown case name. Closed at 63ce66c47a with ring class tool-fault.
- Not filed (not worth the touch, recorded by the filing gate): the landing reserve (p90 131-145 s) passing the 120 s
  door budget; the door defers non-edited checks to the tip check by design under the owner's 120 s limit.

Next: nothing in this bundle.
