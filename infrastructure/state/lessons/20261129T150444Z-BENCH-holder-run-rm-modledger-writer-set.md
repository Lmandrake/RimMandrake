In a holder run, RM_MODLEDGER_WRITER is set to the holder's shard, so selftest_maturation_dispatch.py (and ./publish's pipeline checks that run it) fail with 'may not append to the DISPATCH shard': run them with env -u RM_MODLEDGER_WRITER. The failure is the environment, not the change.
item: RIMMANDRAKE_ROUTE_FLOWWORKS_VISIT_FOURTEEN_FAILURES_BACK
home: skills/using-rimflow/references/traps.md
