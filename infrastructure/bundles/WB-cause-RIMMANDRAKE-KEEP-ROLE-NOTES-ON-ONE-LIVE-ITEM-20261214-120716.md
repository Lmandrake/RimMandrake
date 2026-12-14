# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261214-120716

Unit: the nightly reds of 2026-12-13 and 2026-12-14 (cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM). Seat BENCH, clone /home/mandrake/rmbig/runs/clones/SELFTEST_FIX_EXTENSIONS_TQTM.det.

## Members

| ticket | class | evidence | state |
|---|---|---|---|
| SELFTEST_FIX_EXTENSIONS_TQTM | ALREADY FIXED (9a638d559a) | selftest_extensions.py PASS 100.8 s at ee20692c84 (Transient/bundle_run1.log); not in the FAIL or CRASH lists of the 2026-12-14T11:00Z nightly | CLOSED at 9a638d559a, --ring-class true-reading, after `ops_watch: cleared at 2026-12-14T13:47:58Z` (ledger aac335958c) |
| RIMMANDRAKE_FIX_NIGHTLY_DOOR_C1DA2E811E208 | REAL (one_path_seam) + not reproduced (publish_delta) | one_path_seam FAIL at ee20692c84 on design/RimMandrake/stevedesktop_fourth_game_2026-12-14/sample.py:3 (a hardcoded LocalLow path from 29867e9a40); fixed at 30dd3bc94f, PASS after. publish_delta exits 0 alone at 1da2e811e2 and PASS at ee20692c84 | CLOSED at 30dd3bc94f (ledger aef8466ecc) |

## Groups done

- one_path_seam: sample.py imports LOCALLOW from game_paths; sampler run once on SteveDesktop (prints a reading); test_sampler.py OK. Fresh reader: "No paths need a fresh read."

## Outcome

Every member has an outcome. Not in this bundle: RIMMANDRAKE_FIX_NIGHTLY_DOOR_C741694B0C155 (selftest_test_budgets.py, selftest_weekly_reds.py red at 741694b0c1), a different cause with its own ticket.
