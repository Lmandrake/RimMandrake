# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261213-195958 (cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM)

Unit: rm-detached-bench-rimmandrake-fix-tip-check-red-b4474d3a-1797192107, seat BENCH, Archmagi. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_FIX_TIP_CHECK_RED_B4474D3A | REAL | closed at f9219e087de3 | f9219e087de3 (accept test), ba2781e313e6 (sibling unit test, same cause), 8136cfcfc5 (fresh-reader repair) | none: offline test only |

Group 1 (one cause): b2583087e9 makes `work_router.stale_order` hand a provider mark without the user's words to another
provider while that provider is MEASURED under its line with its reset over 24 hours away (`ORDER_OUT_HOURS`). The
demand line fixtures marked their Codex jobs `provider_order: codex` with no `provider_user`, Codex 20% under a 25% line,
reset 48 h away, so the router placed them on Gemini and they were no longer waits.
`selftest_accept_demand_line.py::scenario_seven_jobs_wait_for_one_account` read `waiting_exclusive` 0, and
`selftest_demand_line.py::t_demand_line_lists_each_wait_with_its_end_event` lost `JOB_CODEX_1`. The fixtures now carry
`provider_user: True`. New `scenario_codex_preferences_are_not_counted_as_waiting` pins the other side (seen red with
`ORDER_OUT_HOURS = 1000`; the seven-jobs scenario seen red with the `excl_counts` increment removed).

Fresh read: sealed on ba2781e313e6 by a Codex reader; two TEST GAPs (exact count parse, raising refresher spacing),
repaired by the reader at 8136cfcfc5; both tests green after (6 and 7 cases).
Not covered: none.
