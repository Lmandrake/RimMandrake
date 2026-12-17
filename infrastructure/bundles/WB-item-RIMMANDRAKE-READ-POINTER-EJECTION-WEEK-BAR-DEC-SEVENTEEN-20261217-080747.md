# WB-item-RIMMANDRAKE-READ-POINTER-EJECTION-WEEK-BAR-DEC-SEVENTEEN-20261217-080747 (item:RIMMANDRAKE_READ_POINTER_EJECTION_WEEK_BAR_DEC_SEVENTEEN)

Unit: rm-detached-bench-rimmandrake-read-pointer-ejection-week-b-1797494880, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_READ_POINTER_EJECTION_WEEK_BAR_DEC_SEVENTEEN | REAL (a reading owed on its date) | reading written; bar FAIL; design returned to the Conductor | see the ledger close | the journal of rm-tip-check.service on Archmagi, 2026-12-10..16 |

Group 1 (one member, a reading): the one-week bar of the pointer ejection reads FAIL on both of its words. Median hold
52 min (lower bound 32 min) against one pass (4.5 min median); worst day 2026-12-10, 621 min (lower bound 563); 6 of 7
days over 120 min. 15 of 194 NEW red reports were ejected; most reds fell back to the hold because the whole-commit
revert conflicted. Of 13 ejections, one reverted a correct commit by a brittle test (b4a3843689, restored in 19 min).
Page: `design/specs/2026-12-04-test-time-budgets/reading_pointer_ejection_week_2026-12-17.md`, with its journal extract.
The instrument reproduces the design page's 25 holds of 2026-12-05..09 (median 82 against 88 min).

Context after group 1: 139112 tokens (GO ON).
Evidence: /mnt/d/ClaudeWork/rimmandrake/scratch/ejweek/ (journal_full.txt, ejections.jsonl, notes.jsonl),
analyzers in /mnt/d/ClaudeWork/rimmandrake/scratch/ejweek_tools/ (holds.py, passes.py).
Not covered: no code changed, so no fresh code read is owed; the page had one fresh Opus read before landing.
