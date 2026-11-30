In a mod holder run, RM_MODLEDGER_WRITER (and RM_MODLEDGER_TOKEN) is set to the holder's shard, so a pipeline selftest that appends to the mod ledger fails for the environment, not the change: before you blame your change for that red, rerun it (and ./publish's pipeline checks that run it) under env -u RM_MODLEDGER_WRITER -u RM_MODLEDGER_TOKEN.
A pipeline selftest run inside a mod holder run inherits RM_MODLEDGER_WRITER and fails in modledger.append (selftest_resume_voided_blind_judge.py, 2 of 20 red on 2026-11-28); the same test passes 20 of 20 under env -u RM_MODLEDGER_WRITER -u RM_MODLEDGER_TOKEN. Before you blame your change for that red, rerun with the variables unset.
- Filed 2026-11-29 (RIMMANDRAKE_ROUTE_FLOWWORKS_VISIT_FOURTEEN_FAILURES_BACK): in a holder run, RM_MODLEDGER_WRITER is set to the holder's shard, so selftest_maturation_dispatch.py (and ./publish's pipeline checks that run it) fail with 'may not append to the DISPATCH shard': run them with env -u RM_MODLEDGER_WRITER. The failure is the environment, not the change.
item: RIMMANDRAKE_ROUTE_FLOWWORKS_VISIT_FOURTEEN_FAILURES_BACK
item: RIMMANDRAKE_SEAL_STEWARD_SECTION_BLIND_JUDGE_READ_IT_FIRST
home: NONE
home: skills/using-rimflow/references/traps.md
