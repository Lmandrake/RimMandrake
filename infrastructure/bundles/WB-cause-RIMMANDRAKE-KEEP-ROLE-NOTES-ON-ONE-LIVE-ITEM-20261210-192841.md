# Work bundle WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261210-192841

Seat: BENCH. Members: 1. State after group 1: every member has an outcome.

| member | outcome | commit | reading |
|---|---|---|---|
| RIMMANDRAKE_FIX_TIP_CHECK_RED_3B93CC53 | closed by the Conductor with commit 6cd9357964 | 6cd9357964e0 | selftest_whole_jobs.py and selftest_accept_route_down.py red at 4a9a20d63e (NameError), green at origin/main 735db5df29; selftest_waiting_starts.py green there |

Cause: commit 1cbec20468 added `WS.restart_frozen(..., files=change_file_block)` in
src/RimMandrake/rimflow/codex_lane.py reconcile_routed, and reconcile_routed never imported change_file_block.
Each routed run with a known end raised NameError inside codex_lane.step, so the Codex lane returned one "blind" row.
Commit 6cd9357964 (a Gemini job for RIMMANDRAKE_FIX_TIP_CHECK_RED_40863188) landed the fix first.
This bundle's identical fix, 5e4c1962cb, was not landed; it stays on the clone branch backup/BENCH-3b93-redundant-fix.
