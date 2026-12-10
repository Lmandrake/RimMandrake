# Work bundle WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261210-185959

Seat: BENCH. Members: 1. State after group 1: every member has an outcome.

| member | outcome | commit | reading |
|---|---|---|---|
| RIMMANDRAKE_FIX_TIP_CHECK_RED_548BF04D | closed | 32d6f79142ce | selftest_list_dispatch.py FAIL 2 before, PASS 0 after; 26 selftests that read list_dispatch.json GREEN |

Cause: commit 1cbec20468 rewrote src/RimMandrake/rimflow/fixtures/settings/rimflow/list_dispatch.json with indent=2.
The rewrite split the one-line code_review_pause and game_work_pause keys that list_dispatch.set_pause edits.
The fix restored the earlier text and kept the five keys that commit 1cbec20468 added.
