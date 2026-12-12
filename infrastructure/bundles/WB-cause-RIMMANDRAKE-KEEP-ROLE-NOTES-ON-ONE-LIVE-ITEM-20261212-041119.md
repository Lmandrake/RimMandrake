# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261212-041119

State: done. 1 member, 1 closed. Segment 1 (2026-12-11, SteveDesktop clone `RIMMANDRAKE_FIX_TIP_CHECK_RED_E9697AE9.det`).

## Classes

- `RIMMANDRAKE_FIX_TIP_CHECK_RED_E9697AE9`: REAL. `src/RimMandrake/Utils/selftest_enomem_read_retried.py` red on main
  (Operations subtests, 0 of 3 attempts seen). Cause: 295d63744b moved `ops_watch.read_json` from `enomem_read`'s three
  backed-off ENOMEM retries onto `monitor_read.read_json(retries=1)`, so two 9p refusals returned None.

## Group 1 (done)

- Shaped (ledger 26d537a71d): one part, `cmd:python3 src/RimMandrake/Utils/selftest_enomem_read_retried.py`, holds_why
  with the red reading on 567822391b (FAILED errors=2, TypeError on None).
- Landed 6d3027d818: `ops_watch.read_json_answer` reads each attempt through `enomem_read.read_json` inside
  `monitor_read.read_with_retry`; the test patches `builtins.open`; the shared-helper boundary page names the rule.
- Fresh read (Codex): no finding on `ops_watch.py`; TEST GAP on the selftest (sleep delays unasserted), repaired by
  the reader at 278259ae42. Read ended. Test green on main after the repair.
