# WB-cause-RIMMANDRAKE-WIDEN-GEMINI-WORKER-TO-WHOLE-JOBS-AND-UNMARKED-CHECKED-TICKETS-20261206-062648

System: cause:RIMMANDRAKE_WIDEN_GEMINI_WORKER_TO_WHOLE_JOBS_AND_UNMARKED_CHECKED_TICKETS. Worker: detached BENCH run, 2026-12-05 (PST).

| member | class | outcome | ledger |
|---|---|---|---|
| RIMMANDRAKE_FIX_GEMINI_WORKER_HANDS_BACK_EVERY_PASS_LANDS_NOTHING | ALREADY FIXED by ef7812d801 (with 8f99d057d1, a72882a82f) | closed | close 24b751a455 |

Evidence: the ticket's acceptance test holds on origin/main: status_rev = c50d39aa8b (gemini-worker: landed
RIMMANDRAKE_READ_FIX_C1AA881D72_WITH_FRESH_EYES, 2026-12-02 17:23 PST), whose STATUS.md has `## Slots`. Live reading in git:
after the fix the worker landed two unmarked checked tickets (79328f7eee, c50d39aa8b); each marked hand-back of
12:37-13:03 PST appears once, none reclaimed. Offline: the two hand-back tests of selftest_gemini_worker.py PASS on current
code and FAIL on a planted fault (the pass returns after a hand-back).
Fixed with no ticket: selftest_time_budget_lint (the-tree) was red on origin (time_budget_lint RED 4: four new `timeout=60`
git calls in maturation_dispatch.py running_code/repair_landing and selftest_repair_at_refusal.py). They now use
time_budget.CALL_S: lint GREEN, selftest_repair_at_refusal PASS, landed 620b2d3df6. Fresh read: sealed, the reader
closed one test gap in selftest_repair_at_refusal.py itself (47e8101b61); the read is over.

State: all members have an outcome. Bundle done.
