# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261214-060410

Cause: RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM. One member.

## Members

| item | class | evidence | outcome |
|---|---|---|---|
| RIMMANDRAKE_FIX_TIP_CHECK_RED_F91566DF | ALREADY FIXED | The tip check's red was "FAIL JawaBenchReviewLabels.cs: hook SavePrefix is patched but not on HOOKS.md". Commit 87ba7a4136 added `SavePrefix[c]` to the JawaBenchReviewLabels.cs row of src/RimMandrake/bridgetools/HOOKS.md. selftest_bridge_hooks.py reads RESULT PASS at 4bd892f303. With that row reverted it reads RESULT FAIL with the same line. | closed at 87ba7a4136 (ledger 0032faf999) |

## Found in the run, no ticket

- src/RimMandrake/rimflow/selftest_entrypoint_inventory.py was red on origin/main: `relentless_usage reached by run chronicle/record/full_scan/gemini/2026-11-02-1242-fea0d696.json:39`. Cause: entrypoint_inventory.classify() read the chronicle's JSON session ratings as run files. Fix: `chronicle/record/` joins HISTORY; tests added, red then green.

## Also fixed in the run, no ticket

- 213caf425a: two FORM reds that ./publish printed on origin/main. selftest_proof_restore_check.py: a stale BASELINE entry for prove_sea_dive_floor.py (SEA_DIVE_PROOF_RESTORE_PRIOR, dropped) removed. selftest_one_path_seam.py: selftest_walk_look_gate.py:347 faked RM_GAME_USERDATA with a LocalLow literal; the fake value no longer names LocalLow.

## State

- Group 1 (the member): closed ALREADY FIXED.
- Group 2 (entrypoint_inventory chronicle red): landed 46af497759.
- Group 3 (two FORM reds): landed 213caf425a.
- Fresh read of 213caf425a, sealed in /mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/213caf425aebf9707bbcd3b0efafec6319b5044e; the reader repaired at 52b461d8ec (split -m argv in JSON schedules; exact RM_GAME_USERDATA assert). The read is complete.
- Bundle done: every member has an outcome.
