# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261217-114702 (cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM)

Unit: rm-detached-bench-rimmandrake-fix-nightly-door-c00d1c47f21-1797508035, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_FIX_NIGHTLY_DOOR_C00D1C47F2165 | REAL (ledger_lint instrument fault) + unreproduced (slot case) | closed at 394a34d881 (ring class tool-fault) | 394a34d881 (ledger_lint fork point; slot case keeps rc and last lines), 5d69756b37 (./acct status ages the cached codex row), 4298b986ca (polish), 2e1b509b73 (Gemini reader repair of the account_plan test gap), c9ee9f8fda (fixer's repair of the Codex reader's sealed findings) | Archmagi ~/rm/nightly at cb52da4275, `ledger_lint.py --rev 00d1c47f2165`, 2026-12-17 4:58 AM PST: old code 3 findings, new code 0; the nightly of 2026-12-18 03:00 PST is the first full run |

Group 1, ledger_lint (one cause): the nightly checked main 00d1c47f2165 in ~/rm/nightly on Archmagi while origin/main
moved on. ledger_lint.py compared the worktree against origin/main, so lines that landed after the checked commit
read NOT_APPEND ("2 findings"). Proof: `ledger_lint.py --rev 00d1c47f2165` read 6 NOT_APPEND before the fix and 0 after;
selftest_ledger_lint.py's three behind-base cases were red before the fix. ledger_lint.py now compares against the
merge-base of the revision and its base (fork_point).

Group 2, selftest_treecheck_slots.py at-most-the-limit-run-at-once: one of four door processes ended after "tree checks:
no check reads a changed path" with no DOOR line and no traceback, and its probe never started. No OOM kill in
rm-door-checks.slice on Archmagi 03:00-03:50 PST (6 kernel kills, all in rm-probe-door-oom, a test that fills it on
purpose). 65 repro rounds green: 35 on SteveDesktop (30 under 20 CPU burners), 30 on Archmagi in ~/rm/nightly. The cause
is unreproduced. The case now prints the exit code and the last 6 lines of a publish with no DOOR line (a planted
SIGKILL read rc -9), so a recurrence names its cause.

Found beside it (no ticket): `./acct status` on SteveDesktop showed the codex row of an 88 h-old frame.json as "100% left
[measured, 11 min old]" while the live meter (`./acct can-use codex`) read 8%. gather_meters now ages the cached row to
now. Red first in selftest_account_plan.py (read 11.0), green after.

Fresh reads: 394a34d881 sealed by Codex with ledger_lint.py FIX (a tree given as --rev exits 0, want 2) and
selftest_ledger_lint.py TEST GAP (unknown --rev with a missing --base). The repair returns to Codex, which is at its
leave line (8% left, line 10%, reset Sun 2026-12-20 11:27 AM PST), so the fixer made the repair, test first
(c9ee9f8fda: a --rev that is no commit exits 2), and Gemini read c9ee9f8fda: PASS on both files. 5d69756b37: read and
repaired by Gemini (2e1b509b73).

Context after group 2: 209835 tokens of 1000000 (GO ON). Evidence: /mnt/d/ClaudeWork/scratch/nightlydoor/ (lint.log, slots.log,
repro*.log, selftests.log, acct_tests.log, publish*.log, fresh*.log).
