# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261205-064620

Worker: detached run rm-detached-bench-rimmandrake-fix-tip-check-red-b477c986-1796453195 (SteveDesktop). All groups done.

One group: five tip-check alarms of 2026-12-04, all cleared on the tip check at origin/main 45dd15519656 (18:11-18:17Z).
No code changed in this run.

| item | class | outcome |
|---|---|---|
| RIMMANDRAKE_FIX_TIP_CHECK_RED_B477C986 | ALREADY FIXED (true reading) | closed at 884891403d9 (with 45f1655e1c); ring 2 was the bypass leak below |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_92423183 | ALREADY FIXED (tool fault) | closed at 857b02c7046 (with 5f8b5c38cb4) |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_14410363 | ALREADY FIXED (tool fault) | closed at 857b02c7046 (with 5f8b5c38cb4) |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_86E854EB | ALREADY FIXED (tool fault) | closed at 857b02c7046 (with 5f8b5c38cb4) |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_5D01CC46 | ALREADY FIXED (tool fault) | closed at 857b02c7046 (with 5f8b5c38cb4) |

The tool fault: the owner's door-bypass variables (RM_PUBLISH_SKIP_*, 8:13 AM PST 2026-12-04) reached the tests that
the tip check ran at bf05cc8fbc7d; the 17:0xZ "red again" notes re-read that same unfixed tip. 857b02c7046 (tip_check
pops them, guarded by a check in selftest_test_budgets.py) and 5f8b5c38cb4 (rm-tip-check UnsetEnvironment) landed
after that tip.

Evidence: `run_selftests.py --only` the five tests on main 85d9b44305, 2026-12-05: PASS 5/5, GREEN
(log /mnt/d/ClaudeWork/rimmandrake/scratch/wb_tipcheck_20261205/selftests.log).
